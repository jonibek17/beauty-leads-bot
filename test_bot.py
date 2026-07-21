import pytest
from bot import extract_instagram_username, get_username

def test_extract_instagram_username():
    # Valid username profile links
    assert extract_instagram_username("https://www.instagram.com/johndoe/") == "johndoe"
    assert extract_instagram_username("https://instagram.com/johndoe") == "johndoe"
    assert extract_instagram_username("https://www.instagram.com/john.doe.123/") == "john.doe.123"
    assert extract_instagram_username("https://www.instagram.com/john_doe/") == "john_doe"
    
    # Path with subsegments (e.g. posts, reels) but starts with username
    assert extract_instagram_username("https://www.instagram.com/johndoe/p/C_12345/") == "johndoe"
    assert extract_instagram_username("https://www.instagram.com/johndoe/reels/") == "johndoe"
    
    # Ignored first segments
    assert extract_instagram_username("https://www.instagram.com/p/C_12345/") is None
    assert extract_instagram_username("https://www.instagram.com/reel/C_12345/") is None
    assert extract_instagram_username("https://www.instagram.com/explore/tags/marketing/") is None
    assert extract_instagram_username("https://www.instagram.com/") is None
    
    # Invalid domains
    assert extract_instagram_username("https://google.com/johndoe") is None

def test_get_username():
    # 1. From URL
    item1 = {
        "link": "https://www.instagram.com/johndoe/",
        "title": "John Doe on Instagram",
        "snippet": "Hello world"
    }
    assert get_username(item1) == "johndoe"
    
    # 2. From URL fallback to @username in Title
    item2 = {
        "link": "https://www.instagram.com/p/C_12345/",
        "title": "John Doe (@johndoe_title) • Instagram photos",
        "snippet": "Check out my new post"
    }
    assert get_username(item2) == "johndoe_title"
    
    # 3. From URL fallback to @username in Snippet
    item3 = {
        "link": "https://www.instagram.com/p/C_12345/",
        "title": "Some Instagram Post",
        "snippet": "Contact us at @johndoe_snippet for pricing!"
    }
    assert get_username(item3) == "johndoe_snippet"
    
    # 4. Unknown fallback
    item4 = {
        "link": "https://www.instagram.com/p/C_12345/",
        "title": "Some Instagram Post",
        "snippet": "No username here"
    }
    assert get_username(item4) == "unknown"
