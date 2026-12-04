import re

def parse_user_agent(ua_string: str) -> str:
    if not ua_string:
        return "Unknown"
        
    device = "Unknown"
    os_name = "Unknown"
    os_version = "Unknown"
    browser = "Unknown/Other"
    language = "Unknown"

    # 1. Parse iOS / Apple Devices
    match_ios_app = re.search(r'\((iPhone\d+,\d+);\s*iOS\s+([\d_]+);', ua_string)
    match_ios_std = re.search(r'\b(iPhone|iPad|iPod)\b.*?OS\s+([\d_]+)\s+like', ua_string)
    
    if match_ios_app:
        device = match_ios_app.group(1)
        os_name = "iOS"
        os_version = match_ios_app.group(2).replace('_', '.')
    elif match_ios_std:
        device = match_ios_std.group(1)
        os_name = "iOS"
        os_version = match_ios_std.group(2).replace('_', '.')

    # 2. Parse Android
    match_android = re.search(r'Android\s+([\d\.]+).*?;\s*([^;]+)\s+Build', ua_string)
    if match_android and os_name == "Unknown":
        os_name = "Android"
        os_version = match_android.group(1)
        device = match_android.group(2).strip()
        
    # 3. Parse Windows
    match_windows = re.search(r'Windows NT\s+([\d\.]+)', ua_string)
    if match_windows and os_name == "Unknown":
        os_name = "Windows"
        os_version = match_windows.group(1)
        device = "PC"
        
    # 4. Parse macOS
    match_mac = re.search(r'Mac OS X\s+([\d_]+)', ua_string)
    if match_mac and os_name == "Unknown":
        os_name = "macOS"
        os_version = match_mac.group(1).replace('_', '.')
        device = "Mac"

    # Map Apple device identifiers
    apple_devices = {
        "iPhone16,2": "iPhone 15 Pro Max",
        "iPhone16,1": "iPhone 15 Pro",
        "iPhone15,5": "iPhone 15 Plus",
        "iPhone15,4": "iPhone 15",
        "iPhone15,3": "iPhone 14 Pro Max",
        "iPhone15,2": "iPhone 14 Pro",
        "iPhone14,8": "iPhone 14 Plus",
        "iPhone14,7": "iPhone 14",
        "iPhone14,3": "iPhone 13 Pro Max",
        "iPhone14,2": "iPhone 13 Pro",
        "iPhone14,5": "iPhone 13",
        "iPhone14,4": "iPhone 13 mini",
        "iPhone13,4": "iPhone 12 Pro Max",
        "iPhone13,3": "iPhone 12 Pro",
        "iPhone13,2": "iPhone 12",
        "iPhone13,1": "iPhone 12 mini",
        "iPhone12,5": "iPhone 11 Pro Max",
        "iPhone12,3": "iPhone 11 Pro",
        "iPhone12,1": "iPhone 11",
        "iPhone14,6": "iPhone SE (3rd Gen)",
        "iPhone12,8": "iPhone SE (2nd Gen)",
        "iPhone8,4": "iPhone SE (1st Gen)",
    }
    
    if device in apple_devices:
        device = apple_devices[device]

    # 5. Parse Browser/App
    if "Instagram" in ua_string:
        browser = "Instagram"
    elif "KAKAOTALK" in ua_string or "KakaoTalk" in ua_string:
        browser = "KakaoTalk"
    elif "NAVER" in ua_string or "Naver" in ua_string:
        browser = "Naver"
    elif "Daum" in ua_string:
        browser = "Daum"
    elif "Line" in ua_string:
        browser = "LINE"
    elif "Twitter" in ua_string:
        browser = "Twitter"
    elif "Chrome" in ua_string or "CriOS" in ua_string:
        browser = "Chrome"
    elif "Firefox" in ua_string or "FxiOS" in ua_string:
        browser = "Firefox"
    elif "Edge" in ua_string or "Edg" in ua_string:
        browser = "Edge"
    elif "Safari" in ua_string and "Version" in ua_string:
        browser = "Safari"
    else:
        browser = "Other"
        
    # 6. Parse Language
    lang_match = re.search(r'\b([a-z]{2}[_-][a-zA-Z]{2})\b', ua_string)
    if lang_match:
        lang_code = lang_match.group(1).replace('_', '-')
        
        # Map common language codes to readable names
        lang_map = {
            "ko-KR": "Korean",
            "en-US": "English (US)",
            "en-GB": "English (UK)",
            "ja-JP": "Japanese",
            "zh-CN": "Chinese (Simplified)",
            "zh-TW": "Chinese (Traditional)",
        }
        # e.g., if lang_code is ko-KR, it becomes "Korean (ko-KR)", if unknown it just shows "fr-FR"
        if lang_code in lang_map:
            language = f"{lang_map[lang_code]} ({lang_code})"
        else:
            language = lang_code
        
    if device == "Unknown" and os_name == "Unknown":
        return ua_string
        
    return f"{device} / OS: {os_name} {os_version} / App: {browser} / Lang: {language}\n<pre>{ua_string}</pre>"
