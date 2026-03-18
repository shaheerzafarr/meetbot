from playwright.sync_api import sync_playwright

def setup_profile():
    with sync_playwright() as p:
        # Creates a persistent browser profile to bypass anti-bot detection
        browser = p.chromium.launch_persistent_context(
            user_data_dir="./meet_profile", 
            headless=False,
            channel="chrome" 
        )
        
        page = browser.pages[0]
        page.goto("https://accounts.google.com")

        input("Log in completely with your university account, then press ENTER in this terminal to save and exit...")
        
        browser.close()

if __name__ == "__main__":
    setup_profile()