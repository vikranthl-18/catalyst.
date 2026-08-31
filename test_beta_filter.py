
import sys
import os
sys.path.append(os.getcwd())
from backend.analyzer import validate_targets
from backend.stock_data import get_market_mood

def test_beta_filter():
    print("Testing Market Context Overlay (Beta Filter)...")
    
    # 1. Test live fetch
    mood = get_market_mood()
    print(f"Live Market Mood: {mood['symbol']} {mood['change_pct']:+.2f}% ({mood['mood']})")
    
    # 2. Mock a bearish mood
    bearish_mood = {"symbol": "SPY", "change_pct": -2.0, "mood": "Bearish", "penalty": -10}
    
    # Sample bullish results
    results = [
        {"score": 85, "risk_assessment": "Strong growth news.", "target_entry": 102.0, "target_exit": 110.0, "stop_loss": 98.0},
        {"score": 55, "risk_assessment": "Moderate news.", "target_entry": 100.5, "target_exit": 103.0, "stop_loss": 97.0}
    ]
    
    # Store original scores for comparison
    original_scores = [r['score'] for r in results]
    
    sanity_data = {"current_price": 100.0}
    
    validated = validate_targets(results, sanity_data, market_mood=bearish_mood)
    
    print("\nVerification Results (Bearish Market SPY -2.0%):")
    for i, final in enumerate(validated):
        orig_score = original_scores[i]
        print(f"Original Score: {orig_score} -> Adjusted Score: {final['score']}")
        print(f"Risk Assessment: {final['risk_assessment']}")
        
        if orig_score > 60:
            assert final['score'] == orig_score - 10
            print("✓ Penalty correctly applied to bullish score.")
        else:
            assert final['score'] == orig_score
            print("✓ No penalty applied to neutral/bearish score.")

if __name__ == "__main__":
    test_beta_filter()
