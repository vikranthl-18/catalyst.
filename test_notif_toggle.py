
import sys
import os
sys.path.append(os.getcwd())
from backend.database import toggle_notifications, get_user_notification_status, add_user
from backend.notifications import send_email

def test_notification_toggle():
    print("Testing Notification Pause/Restart Logic...")
    
    test_email = "test_user_notif@example.com"
    add_user(test_email, None) # Ensure user exists
    
    # 1. Initial Status (Should be True/Enabled by default)
    initial_status = get_user_notification_status(test_email)
    print(f"Initial Status for {test_email}: {initial_status}")
    assert initial_status == True
    
    # 2. Toggle to False (Pause)
    new_status = toggle_notifications(test_email)
    print(f"Status after toggle 1: {new_status}")
    assert new_status == False
    
    # 3. Verify email logic (mock)
    print("Sending mock pause email...")
    success = send_email(test_email, "Catalyst Notifications PAUSED", "Your alerts are paused.")
    assert success == True
    
    # 4. Toggle back to True (Restart)
    final_status = toggle_notifications(test_email)
    print(f"Status after toggle 2: {final_status}")
    assert final_status == True
    
    print("✓ Notification toggle logic verified successfully.")

if __name__ == "__main__":
    test_notification_toggle()
