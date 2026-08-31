
import sys
import os
sys.path.append(os.getcwd())
from backend.database import get_top_mistakes

def verify_mistakes():
    print("Verifying Self-Learning Feedback Loop (Mistake Retrieval)...")
    
    mistakes = get_top_mistakes(limit=5)
    
    if not mistakes:
        print("i No significant historical mistakes found yet (Database might be clean or needs more 24h performance data).")
    else:
        print(f"✓ Found {len(mistakes)} historical mistakes to feed back into AI:")
        for i, m in enumerate(mistakes):
            print(f"  {i+1}. {m}")
            
    # Logic check: Verify if the function returns strings
    assert all(isinstance(m, str) for m in mistakes)

if __name__ == "__main__":
    verify_mistakes()
