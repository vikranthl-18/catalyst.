import subprocess
import sys
import os

TEST_FILES = [
    "test_beta_filter.py",
    "test_circuit_breaker.py",
    "test_live_trigger.py",
    "test_market.py",
    "test_notif_toggle.py",
    "test_price.py",
    "test_self_learning.py",
    "test_target_fix.py"
]

def run_tests():
    print("==================================================")
    print("          CATALYST BACKEND TEST RUNNER            ")
    print("==================================================")
    
    passed_tests = []
    failed_tests = []
    
    for test_file in TEST_FILES:
        if not os.path.exists(test_file):
            print(f"⚠️  {test_file} not found, skipping.")
            continue
            
        print(f"\n🏃 Running {test_file}...")
        try:
            # Run the test using the same virtualenv python
            result = subprocess.run(
                [sys.executable, test_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            print(result.stdout)
            print(f"✅ {test_file} PASSED")
            passed_tests.append(test_file)
        except subprocess.CalledProcessError as e:
            print(e.stdout)
            print(e.stderr, file=sys.stderr)
            print(f"❌ {test_file} FAILED with exit code {e.returncode}")
            failed_tests.append(test_file)
        except Exception as e:
            print(f"❌ {test_file} encountered an error: {e}")
            failed_tests.append(test_file)
            
    print("\n==================================================")
    print("                 TEST SUMMARY                     ")
    print("==================================================")
    print(f"Total Tests Run: {len(passed_tests) + len(failed_tests)}")
    print(f"Passed: {len(passed_tests)}")
    print(f"Failed: {len(failed_tests)}")
    
    if failed_tests:
        print("\nFailed Tests:")
        for t in failed_tests:
            print(f" - {t}")
        sys.exit(1)
    else:
        print("\n🎉 All tests passed successfully!")
        sys.exit(0)

if __name__ == "__main__":
    run_tests()
