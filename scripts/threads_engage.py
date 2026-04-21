#!/usr/bin/env python3
"""
threads-auto-engage — automate like + comment on threads.net

Usage:
    python threads_engage.py -likes <N> [-keyword <keywords>] [--profile <path>]

    -likes N           Number of like+comment cycles per keyword (required)
    -keyword           Keywords to search. Supports two formats:
                       - Comma-separated: -keyword 韩国旅游,韩国医美,釜山医美
                       - Slash in parentheses: -keyword (韩国旅游/韩国医美/釜山医美)
    --profile PATH     Path to Chrome user-data-dir (default: Windows default path)

Examples:
    python threads_engage.py -likes 3
        → Scroll home feed, like+comment on 3 posts

    python threads_engage.py -likes 3 -keyword 韩国旅游,韩国医美
        → Search "韩国旅游", like+comment 3 posts
        → Search "韩国医美", like+comment 3 posts
        → Total: 6 interactions

    python threads_engage.py -likes 2 -keyword (韩国旅游/韩国/kpop)
        → Search "韩国旅游", like+comment 2 posts
        → Search "韩国", like+comment 2 posts
        → Search "kpop", like+comment 2 posts
        → Total: 6 interactions
"""

import subprocess
import sys
import os
import json
import time
import random
import re
import csv
import argparse
from datetime import datetime
from urllib.parse import quote

# Fix Windows console encoding for Chinese characters
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Groq API (OpenAI-compatible)
try:
    from openai import OpenAI
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("[!] openai package not installed. Install with: pip install openai")
    print("[!] Falling back to template-based comments.")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
PROFILE_BASE = os.path.join(os.environ["USERPROFILE"],
    "AppData", "Local", "Google", "Chrome", "User Data", "qclaw_threads_profile"
)
LOG_FILE = os.path.join(os.environ["USERPROFILE"], ".qclaw", "memory",
                         "threads-engage-log.csv")

XB_SCRIPT = r"C:\Program Files\QClaw\resources\openclaw\config\skills\xbrowser\scripts\xb.cjs"

# Groq API config
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "llama-3.1-8b-instant"  # Free, fast model

# ---------------------------------------------------------------------------
# Groq LLM Integration
# ---------------------------------------------------------------------------

def get_groq_client():
    """Get Groq client (OpenAI-compatible)."""
    if not GROQ_AVAILABLE:
        return None
    if not GROQ_API_KEY:
        return None
    return OpenAI(
        api_key=GROQ_API_KEY,
        base_url=GROQ_BASE_URL
    )


def _detect_language(text):
    """Detect the language of post text for context-aware comment generation."""
    cjk = [c for c in text if '\u4e00' <= c <= '\u9fff']
    cjk_ratio = len(cjk) / max(len(text), 1)

    kr = [c for c in text if '\uac00' <= c <= '\ud7af' or '\u1100' <= c <= '\u11ff']
    kr_ratio = len(kr) / max(len(text), 1)

    jp = [c for c in text if '\u3040' <= c <= '\u309f' or '\u30a0' <= c <= '\u30ff']
    jp_ratio = len(jp) / max(len(text), 1)

    if kr_ratio > 0.15:
        return "Korean"
    if jp_ratio > 0.15:
        return "Japanese"
    if cjk_ratio > 0.1:
        return "Traditional Chinese (繁體中文)"
    return "the same language as the post"


def generate_comment_llm(post_text, keyword=None):
    """Generate contextual comment using Groq LLM."""
    client = get_groq_client()
    
    if not client:
        return None
    
    # Detect language and build context
    lang = _detect_language(post_text)
    context = ""
    if keyword:
        context = f"The user searched for '{keyword}' and found this post. "
    
    prompt = f"""{context}Write a brief, casual reply to this Threads post.

CRITICAL: You MUST write your reply in {lang}. Do NOT use any other language.

Rules:
- 1-2 sentences max
- Natural, conversational tone — like a real person leaving a comment
- No hashtags
- No emojis (or max 1 emoji)
- Respond to the actual content of the post, be genuine
- If it's a question, give a helpful brief answer
- If it's sharing info, show appreciation or ask a follow-up

Post content:
"{post_text}"

Reply:"""

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0.8,
        )
        comment = response.choices[0].message.content.strip()
        # Clean up quotes if LLM added them
        comment = comment.strip('"\'')
        return comment
    except Exception as e:
        print(f"[!] Groq API error: {e}")
        return None


def generate_comment_template(post_text, keyword=None):
    """Generate comment from templates (fallback when no API)."""
    
    # Keyword-specific templates
    if keyword:
        keyword_templates = {
            "韩国旅游": [
                "这个很有帮助，谢谢分享！",
                "刚好在计划去韩国，看到这个太好了",
                "收藏了！请问有什么推荐的地方吗？",
                "看起来很棒，请问是哪个城市呢？",
                "谢谢分享，正好需要这些信息",
            ],
            "韩国医美": [
                "请问是在哪家医院做的呢？",
                "效果看起来很自然，能分享一下吗？",
                "刚好在了解这个，谢谢分享",
                "请问恢复期大概多久？",
                "收藏了，正准备去韩国做",
            ],
            "釜山": [
                "釜山真的很美！",
                "请问这个是在釜山哪里呢？",
                "看起来很棒，下次要去",
                "谢谢分享，正好计划去釜山",
            ],
            "kpop": [
                "超喜欢这个！",
                "哪首歌？好想知道",
                "同款！爱了",
                "太好看了吧",
                "求链接或更多信息！",
            ],
        }
        
        # Check if keyword matches any template category
        for key, templates in keyword_templates.items():
            if key.lower() in keyword.lower():
                return random.choice(templates)
    
    # Generic templates based on post content
    post_lower = post_text.lower()
    
    # Question posts
    if "?" in post_text or "吗" in post_text or "什么" in post_text:
        question_replies = [
            "好问题，我也想知道",
            "有人知道吗？同问",
            "蹲一个答案",
            "跟着了解一下",
        ]
        return random.choice(question_replies)
    
    # Recommendation/sharing posts
    if any(word in post_lower for word in ["推荐", "分享", "攻略", "tips"]):
        share_replies = [
            "很有帮助，谢谢分享！",
            "收藏了！",
            "刚好需要这个，太及时了",
            "请问还有更多相关信息吗？",
        ]
        return random.choice(share_replies)
    
    # Photo/travel posts
    if any(word in post_lower for word in ["图", "照片", "旅", "游", "好看", "美"]):
        photo_replies = [
            "好漂亮！在哪里呢？",
            "太美了吧",
            "风景真不错",
            "拍得很好看",
        ]
        return random.choice(photo_replies)
    
    # Default templates
    default_replies = [
        "谢谢分享",
        "有道理",
        "学到了",
        "同感",
        "说得好",
        "确实是这样",
        "很实用的信息",
    ]
    return random.choice(default_replies)


def generate_comment(post_text, keyword=None):
    """Generate comment using Groq API, fallback to templates."""
    
    # Try LLM first
    comment = generate_comment_llm(post_text, keyword)
    
    if comment:
        print(f"[+] LLM generated: \"{comment}\"")
        return comment
    
    # Fallback to templates
    comment = generate_comment_template(post_text, keyword)
    print(f"[+] Template: \"{comment}\"")
    return comment

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _node():
    return os.environ.get("QCLAW_CLI_NODE_BINARY", "node")

def _run_xb(*args, browser="chrome", headed=False, timeout=25000):
    """Run an xb command. Returns parsed JSON or dict with error."""
    cmd = [_node(), XB_SCRIPT, "run", "--browser", browser]
    if headed:
        cmd.append("--headed")
    if timeout != 25000:
        cmd.extend(["--timeout", str(timeout)])
    cmd.extend(args)

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = result.stdout.strip()
    if not out:
        out = result.stderr.strip()

    try:
        return json.loads(out)
    except Exception:
        return {"ok": False, "error": out}


def wait_random(min_s=3.0, max_s=7.0):
    """Wait a random amount of time."""
    time.sleep(random.uniform(min_s, max_s))


def parse_keywords(keyword_arg):
    """
    Parse keywords from argument. Supports two formats:
    - Comma-separated: "kw1,kw2,kw3"
    - Slash in parentheses: "(kw1/kw2/kw3)"
    
    Returns list of keywords as-is (no translation).
    """
    if not keyword_arg:
        return []
    
    kw = keyword_arg.strip()
    
    # Check for parentheses format: (kw1/kw2/kw3)
    if kw.startswith("(") and kw.endswith(")"):
        inner = kw[1:-1]
        keywords = [k.strip() for k in inner.split("/") if k.strip()]
    else:
        # Comma-separated format
        keywords = [k.strip() for k in kw.split(",") if k.strip()]
    
    return keywords


def ensure_profile_dir():
    """Create the Chrome profile directory if it doesn't exist."""
    if not os.path.exists(PROFILE_BASE):
        os.makedirs(PROFILE_BASE, exist_ok=True)
        print(f"[+] Created Chrome profile directory: {PROFILE_BASE}")
    else:
        print(f"[+] Using existing Chrome profile: {PROFILE_BASE}")


def log_result(keyword, author, comment, status):
    """Append a result row to the CSV log."""
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    file_exists = os.path.isfile(LOG_FILE)

    with open(LOG_FILE, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Keyword", "Post Author", "Comment Sent", "Status", "Timestamp"])
        writer.writerow([keyword, author, comment, status, datetime.now().isoformat()])


def display_summary(results):
    """Print final summary table."""
    print("\n" + "=" * 80)
    print(f"  Threads Auto-Engage — Summary ({len(results)} interactions)")
    print("=" * 80)
    print(f"  {'Keyword':<15} {'Author':<18} {'Comment':<35} Status")
    print("-" * 80)
    for r in results:
        comment = r["comment"][:32] + ("..." if len(r["comment"]) > 32 else "")
        print(f"  {r['keyword']:<15} @{r['author']:<16} \"{comment:<35}\" {r['status']}")
    print("=" * 80)
    print(f"\n[+] Log file: {LOG_FILE}")


# ---------------------------------------------------------------------------
# Browser Actions
# ---------------------------------------------------------------------------

def init_browser():
    """Initialize xbrowser."""
    print("[*] Initializing xbrowser...")
    cmd = [_node(), XB_SCRIPT, "init"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = result.stdout.strip()
    if not out:
        out = result.stderr.strip()
    
    try:
        data = json.loads(out)
    except Exception:
        data = {"ok": False, "error": out}
    
    if not data.get("ok"):
        print(f"[!] Init failed: {data.get('error')}")
        sys.exit(1)
    print("[+] xbrowser ready")


def open_threads():
    """Open threads.net home feed."""
    print("[*] Opening threads.net...")
    result = _run_xb("open", "https://www.threads.net", headed=True)
    if not result.get("ok"):
        print(f"[!] Failed to open threads.net: {result.get('error')}")
        sys.exit(1)
    _run_xb("wait", "--load", "networkidle", headed=True)
    print("[+] threads.net loaded")


def search_keyword(keyword):
    """Search for a keyword on Threads — pass through exactly as typed, no modification."""
    print(f"[*] Searching for: {keyword}")
    
    # URL-encode but preserve the exact keyword bytes (no translation, no locale forcing)
    encoded_kw = quote(keyword, safe="")
    search_url = f"https://www.threads.net/search?q={encoded_kw}"
    
    result = _run_xb("open", search_url, headed=True)
    if not result.get("ok"):
        print(f"[!] Failed to search: {result.get('error')}")
        return False
    
    _run_xb("wait", "--load", "networkidle")
    time.sleep(2)
    print(f"[+] Search results loaded for: {keyword}")
    return True


def check_logged_in():
    """Check if user is logged in by looking for login CTAs."""
    snap = _run_xb("snapshot", "-i", "-c")
    if not snap.get("ok"):
        return False
    
    tree_text = json.dumps(snap.get("data", {}), ensure_ascii=False).lower()
    
    # Logged-out indicators
    logged_out = ["log in", "sign up", "sign in", "create account", "login"]
    for kw in logged_out:
        if kw in tree_text:
            return False
    return True


def _get_elements(snap):
    """Get elements dict from xb snapshot, handling nested 'result' wrapper."""
    data = snap.get("data", {})
    result_data = data.get("result", data)  # support both flat and nested
    # xbrowser uses 'data': {'refs': {...}, 'snapshot': '...'}
    inner_data = result_data.get("data", result_data)
    # xbrowser uses 'refs' key, not 'elements'
    elements = inner_data.get("refs", inner_data.get("elements", {}))
    # Return as list of element objects (each with ref, name, role, etc.)
    if isinstance(elements, dict):
        # Convert {"e1": {...}, "e2": {...}} to [{"ref": "e1", ...}, {"ref": "e2", ...}]
        return [{"ref": k, **v} for k, v in elements.items()]
    return elements

def scroll_to_next_post():
    """Scroll down to reveal next post."""
    px = random.randint(400, 700)
    _run_xb("scroll", "down", str(px))
    time.sleep(random.uniform(1.5, 2.5))


def get_post_info():
    """Get post text and author from current viewport."""
    snap = _run_xb("snapshot", "-i", "-c")
    if not snap.get("ok"):
        return None, None
    
    elements = _get_elements(snap)
    
    # Extract post text - look for elements with substantial text content
    post_texts = []
    for el in elements:
        role = (el.get("role", "") or "").lower()
        name = (el.get("name", "") or "").strip()
        
        # Articles or generic containers with substantial text
        if role == "article" and name and len(name) > 20:
            post_texts.append(name)
        # Also check for generic containers that might hold post content
        elif role == "generic" and name and len(name) > 50:
            # Filter out navigation/UI elements
            if not any(kw in name.lower() for kw in ["home", "search", "create", "profile", "notification"]):
                post_texts.append(name)
    
    # Fallback: look for longest text content
    if not post_texts:
        for el in elements:
            name = (el.get("name", "") or "").strip()
            if name and len(name) > 40:
                post_texts.append(name)
    
    post_text = post_texts[0] if post_texts else ""
    post_text = post_text[:1200]  # Truncate for LLM
    
    # Extract author (@username) - look in links
    author = None
    for el in elements:
        role = (el.get("role", "") or "").lower()
        name = (el.get("name", "") or "").strip()
        # User profile links often have the username
        if role == "link" and name and not name.startswith("http"):
            # Check if it looks like a username (no spaces, reasonable length)
            if len(name) < 30 and " " not in name:
                author = name
                break
    
    return post_text, author


def like_post():
    """Click the Like button. Returns True if successful."""
    snap = _run_xb("snapshot", "-i", "-c")
    if not snap.get("ok"):
        return False
    
    elements = _get_elements(snap)
    
    for el in elements:
        ref = el.get("ref", "")
        attrs = el.get("attributes", {})
        name = (el.get("name", "") or "").lower()
        text = (el.get("text", "") or "").lower()
        # Support both aria-label (in attributes) and name fields
        label = (attrs.get("aria-label", "") or name).lower()
        
        # Find un-liked heart (aria-label/name "Like", not "Unlike")
        if "like" in label and "unlike" not in label:
            result = _run_xb("click", f"@{ref}")
            return result.get("ok", False)
        if "like" in text and "unlike" not in text and len(text) < 20:
            result = _run_xb("click", f"@{ref}")
            return result.get("ok", False)
    
    return False


def click_reply():
    """Click the Reply button to open composer."""
    snap = _run_xb("snapshot", "-i", "-c")
    if not snap.get("ok"):
        return None
    
    elements = _get_elements(snap)
    
    for el in elements:
        ref = el.get("ref", "")
        attrs = el.get("attributes", {})
        name = (el.get("name", "") or "").lower()
        text = (el.get("text", "") or "").lower()
        label = (attrs.get("aria-label", "") or name).lower()
        
        if "reply" in label or "reply" in text:
            result = _run_xb("click", f"@{ref}")
            if result.get("ok"):
                time.sleep(random.uniform(1.0, 1.5))
                return True
    return False


def type_comment(text):
    """Type comment into the reply textarea (character by character)."""
    snap = _run_xb("snapshot", "-i", "-c")
    if not snap.get("ok"):
        return False
    
    elements = _get_elements(snap)
    
    # Find textarea or contenteditable
    textarea_ref = None
    for el in elements:
        tag = (el.get("tag", "") or "").lower()
        role = (el.get("role", "") or "").lower()
        attrs = el.get("attributes", {})
        
        if tag == "textarea" or role == "textbox":
            textarea_ref = el.get("ref")
            break
        if attrs.get("contenteditable") == "true":
            textarea_ref = el.get("ref")
            break
    
    if not textarea_ref:
        print("[!] Could not find reply textarea")
        return False
    
    # Click to focus
    _run_xb("click", f"@{textarea_ref}")
    time.sleep(random.uniform(0.3, 0.5))
    
    # Clear any existing text first (fill with empty string)
    _run_xb("fill", f"@{textarea_ref}", "")
    time.sleep(random.uniform(0.2, 0.4))
    
    # Re-click to re-focus after fill
    _run_xb("click", f"@{textarea_ref}")
    time.sleep(random.uniform(0.2, 0.3))
    
    # Type the text character-by-character (xbrowser type = append mode)
    result = _run_xb("type", f"@{textarea_ref}", text)
    if not result.get("ok"):
        return False
    
    # Wait before pressing Enter (simulates human reading their comment)
    time.sleep(random.uniform(0.8, 1.5))
    
    # Submit
    _run_xb("press", "Enter")
    time.sleep(random.uniform(2.0, 3.0))
    
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Automate like + comment on threads.net",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("-likes", type=int, required=True, help="Like+comment cycles per keyword")
    parser.add_argument("-keyword", type=str, default=None, help="Keywords (comma-separated or parentheses)")
    parser.add_argument("--profile", type=str, default=None, help="Chrome profile path")
    
    args = parser.parse_args()
    
    # Parse keywords
    keywords = parse_keywords(args.keyword)
    likes_per = args.likes
    
    ensure_profile_dir()
    init_browser()
    
    # Summary
    if keywords:
        total = len(keywords) * likes_per
        print(f"\n[*] KEYWORD SEARCH MODE")
        print(f"    Keywords: {len(keywords)}")
        print(f"    Likes per keyword: {likes_per}")
        print(f"    Total interactions: {total}")
        for kw in keywords:
            print(f"      - {kw}")
    else:
        print(f"\n[*] HOME FEED MODE")
        print(f"    Total interactions: {likes_per}")
    
    # ---- First page load ----
    if keywords:
        search_keyword(keywords[0])
    else:
        open_threads()
    
    # ---- Login check ----
    print("[*] Checking login state...")
    if not check_logged_in():
        print()
        print("=" * 60)
        print("  ACTION REQUIRED — Log into Threads.net")
        print("  in the Chrome window that just opened.")
        print("  Waiting 60 seconds for manual login...")
        print("=" * 60)
        import time as time_module
        for remaining in range(60, 0, -5):
            print(f"    Auto-continuing in {remaining}s...", flush=True)
            time_module.sleep(5)
            if check_logged_in():
                print("[+] Login detected!")
                break
        else:
            print("[!] No login detected after 60s. Continuing anyway...")
    
    # ---- Main loop ----
    results = []
    
    if keywords:
        for kw_idx, keyword in enumerate(keywords):
            print(f"\n{'='*60}")
            print(f"  KEYWORD {kw_idx + 1}/{len(keywords)}: {keyword}")
            print(f"{'='*60}")
            
            if kw_idx > 0:
                search_keyword(keyword)
            
            for i in range(1, likes_per + 1):
                print(f"\n[*] Interaction {i}/{likes_per} for '{keyword}'")
                
                try:
                    # Scroll
                    scroll_to_next_post()
                    
                    # Like
                    if not like_post():
                        print("[!] Could not like, skipping...")
                        continue
                    print(f"[+] Liked")
                    
                    # Get post info
                    post_text, author = get_post_info()
                    if not post_text:
                        print("[!] Could not read post, skipping...")
                        continue
                    author = author or f"user_{len(results)+1}"
                    print(f"[+] @{author}: \"{post_text[:60]}...\"")
                    
                    # Generate comment (Groq API or template)
                    comment = generate_comment(post_text, keyword)
                    
                    # Click Reply button
                    if not click_reply():
                        print("[!] Could not open reply box, skipping...")
                        log_result(keyword, author, comment, "reply_failed")
                        results.append({"keyword": keyword, "author": author, "comment": comment, "status": "reply_failed"})
                        continue
                    
                    # Type and submit comment
                    if type_comment(comment):
                        print(f"[+] Comment sent!")
                        log_result(keyword, author, comment, "success")
                        results.append({"keyword": keyword, "author": author, "comment": comment, "status": "success"})
                    else:
                        print("[!] Failed to submit comment")
                        log_result(keyword, author, comment, "submit_failed")
                        results.append({"keyword": keyword, "author": author, "comment": comment, "status": "submit_failed"})
                    
                    # Random delay before next interaction
                    wait_random()
                    
                except KeyboardInterrupt:
                    print("\n[!] Interrupted")
                    break
                except Exception as e:
                    print(f"[!] Error: {e}")
                    wait_random()
            
            # Pause between keywords
            if kw_idx < len(keywords) - 1:
                wait_random(2, 4)
    
    else:
        # Home feed mode
        for i in range(1, likes_per + 1):
            print(f"\n[*] Interaction {i}/{likes_per}")
            
            try:
                scroll_to_next_post()
                
                if not like_post():
                    print("[!] Could not like, skipping...")
                    continue
                print(f"[+] Liked")
                
                post_text, author = get_post_info()
                if not post_text:
                    print("[!] Could not read post, skipping...")
                    continue
                author = author or f"user_{i}"
                print(f"[+] @{author}: \"{post_text[:60]}...\"")
                
                # Generate comment (Groq API or template)
                comment = generate_comment(post_text)
                
                # Click Reply button
                if not click_reply():
                    print("[!] Could not open reply box, skipping...")
                    log_result("home", author, comment, "reply_failed")
                    results.append({"keyword": "home", "author": author, "comment": comment, "status": "reply_failed"})
                    continue
                
                # Type and submit comment
                if type_comment(comment):
                    print(f"[+] Comment sent!")
                    log_result("home", author, comment, "success")
                    results.append({"keyword": "home", "author": author, "comment": comment, "status": "success"})
                else:
                    print("[!] Failed to submit comment")
                    log_result("home", author, comment, "submit_failed")
                    results.append({"keyword": "home", "author": author, "comment": comment, "status": "submit_failed"})
                
                wait_random()
                
            except KeyboardInterrupt:
                print("\n[!] Interrupted")
                break
            except Exception as e:
                print(f"[!] Error: {e}")
                wait_random()
    
    display_summary(results)
    
    print("\n[*] Stopping browser...")
    _run_xb("stop", "chrome")
    print("[+] Done")


if __name__ == "__main__":
    main()
