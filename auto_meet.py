import asyncio
import json
import time
from playwright.async_api import async_playwright

# Load configuration and schedule
def load_config():
    with open('config.json', 'r') as file:
        return json.load(file)

config = load_config()
EMAIL = config['email']
PASSWORD = config['password']
SCHEDULE = config['schedule']

async def handle_login(page):
    """Attempts to auto-fill Google login UI if signed out."""
    print("Session expired! Attempting auto-login...")
    try:
        # Check if email input is visible
        if await page.locator('input[type="email"]').is_visible(timeout=5000):
            await page.fill('input[type="email"]', EMAIL)
            await page.keyboard.press("Enter")
            await asyncio.sleep(4) # Wait for password page transition
            
        # Check if password input is visible
        if await page.locator('input[type="password"]').is_visible(timeout=5000):
            await page.fill('input[type="password"]', PASSWORD)
            await page.keyboard.press("Enter")
            await asyncio.sleep(6) # Wait for login to complete
            
        # Check if we are still stuck on a Google Accounts page (Captcha/2FA)
        if "accounts.google.com" in page.url:
            print("CRITICAL: Auto-login failed. Google is likely asking for 2FA or a Captcha.")
            return False
            
        print("Auto-login successful!")
        return True
        
    except Exception as e:
        print(f"Login UI handling failed: {e}")
        return False

async def join_meeting_tab(context, meet_link):
    print(f"Opening new tab for {meet_link}...") 
    page = await context.new_page() 
    
    try:
        await page.goto(meet_link, wait_until="load", timeout=60000)
        await page.wait_for_timeout(5000)
        await page.bring_to_front()
        
        # If we got redirected to the sign-in page, trigger the login handler
        if "accounts.google.com/signin" in page.url:
            success = await handle_login(page)
            if not success:
                print("Cannot proceed to meeting. Closing tab.")
                await page.close()
                return
            # If login succeeded, go to the meet link again
            await page.goto(meet_link, wait_until="load", timeout=60000)
            await page.wait_for_timeout(5000)
            
        # Turn off camera + mic
        await page.keyboard.press("Control+d")
        await asyncio.sleep(1)
        await page.keyboard.press("Control+e")
        await asyncio.sleep(1)

        print(f"Attempting to join {meet_link}...")
        
        for attempt in range(15): 
            try:
                if await page.locator("button:has-text('Join now')").is_visible():
                    await page.locator("button:has-text('Join now')").click()
                    print(f"Successfully joined: {meet_link}")
                    break
                elif await page.locator("button:has-text('Ask to join')").is_visible():
                    await page.locator("button:has-text('Ask to join')").click()
                    print(f"Asked to join: {meet_link}")
                    break
                elif await page.locator("text=Join anyway").is_visible() or await page.locator("text=Meeting has not started").is_visible():
                    print(f"Meeting not started... refreshing {meet_link}")
                    await asyncio.sleep(15)
                    await page.reload(wait_until="load", timeout=60000)
                    await asyncio.sleep(5)
            except Exception:
                pass
            await asyncio.sleep(2)

        # Keep tab open for 1.5 hours
        await asyncio.sleep(5400)

    except Exception as e:
        print(f"Error in meeting {meet_link}: {e}")
    finally:
        await page.close() 

async def main():
    async with async_playwright() as p:
        print("Launching browser profile...")
        context = await p.chromium.launch_persistent_context(
            user_data_dir="./meet_profile",
            headless=False,
            channel="chrome",
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--mute-audio"
            ],
            permissions=["camera", "microphone"]
        )
            
        print("Scheduler running. Waiting for meetings...")
        joined_today = set() 
        
        while True:
            current_time = time.strftime("%H:%M")
            current_day = time.strftime("%A") # Gets the day name (e.g., "Monday")
            
            if current_time == "00:00":
                joined_today.clear()
                
            # Get today's meetings from the config file
            todays_meetings = SCHEDULE.get(current_day, [])
                
            for meeting in todays_meetings:
                meet_time = meeting["time"]
                link = meeting["link"]
                
                if current_time == meet_time:
                    meeting_id = f"{current_time}-{link}"
                    
                    if meeting_id not in joined_today:
                        print(f"[{current_time}] Triggering {current_day} meeting: {link}")
                        joined_today.add(meeting_id)
                        
                        asyncio.create_task(join_meeting_tab(context, link))
                        await asyncio.sleep(3) 
            
            await asyncio.sleep(10)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nScheduler stopped manually.")