# test_runner.py

import os
from datetime import datetime

# Import the main pipeline function from your application
from main import run_full_pipeline

# The test cases you want to run
TEST_CASES = [
    {"id": "T01", "name": "Simple Count", "question": "How many films are in the database?", "expected_keywords": ["1000"]},
    {"id": "T02", "name": "Simple List", "question": "List all the film categories.", "expected_keywords": ["Action", "Comedy", "Horror", "Family"]},
    {"id": "T03", "name": "Simple Aggregation", "question": "What is the total revenue from all rental payments?", "expected_keywords": ["67416"]},
    {"id": "T04", "name": "Single Join with Filter", "question": "What are the titles of the films in the 'Horror' category?", "expected_keywords": ["ALIEN CENTER", "FRIDAY HOLIDAY", "SATURDAY LAMBS"]},
    {"id": "T05", "name": "Multi-Join with Complex Filter", "question": "What are the top 5 most rented films for customers in Canada?", "expected_keywords": ["BUCKET BROTHERHOOD", "ROCKETEER MOTHER", "FORWARD TEMPLE"]},
    {"id": "T06", "name": "Date-based Aggregation", "question": "How many rentals occurred each month in 2005?", "expected_keywords": ["2005-05", "2005-06", "2005-07", "2005-08"]},
    {"id": "T07", "name": "Complex Logic with HAVING", "question": "Find the full names of customers who have rented more than 35 films.", "expected_keywords": ["ELEANOR HUNT", "KARL SEAL", "CLARA SHAW"]},
    {"id": "T08", "name": "Ranking with Window Function", "question": "Who is the top customer (by total payment amount) for each store?", "expected_keywords": ["KARL SEAL", "MARION SNYDER"]},
    {"id": "T09", "name": "Time-Series with Window Function", "question": "What is the month-over-month rental growth percentage for the year 2005?", "expected_keywords": ["growth", "percentage"]},
    {"id": "T10", "name": "Case-Insensitive Search", "question": "Find all actors with the last name 'GUINESS'.", "expected_keywords": ["PENELOPE", "WHOOPI", "JENNIFER"]},
    {"id": "T11", "name": "NULL Value Handling", "question": "List all rentals that have not yet been returned.", "expected_keywords": ["return_date is NULL", "not yet returned"]},
    {"id": "T12", "name": "Subquery Usage", "question": "Find all films that have never been rented.", "expected_keywords": ["no films", "never been rented", "all films have been rented"]},
    {"id": "T13", "name": "Multiple Aggregations", "question": "For each film category, find the number of films, the average rental duration, and the total number of times films in that category have been rented.", "expected_keywords": ["Sports", "Music", "Games", "average"]},
    {"id": "T14", "name": "CTE Usage", "question": "What is the average time between rentals for customers who have rented more than 20 times?", "expected_keywords": ["average", "time", "days"]}
]

def generate_and_save_report(results_log, summary):
    """Generates a Markdown report and saves it to a file."""
    
    # --- Build the Markdown String ---
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_lines = [
        f"# Test Suite Report",
        f"**Generated on:** {timestamp}\n",
        "## 📊 Summary",
        "| Metric         | Value |",
        "|----------------|-------|",
        f"| Total Tests    | {summary['total']}   |",
        f"| ✅ Passed      | {summary['passed']}   |",
        f"| ❌ Failed      | {summary['failed']}   |",
        f"| Success Rate   | {summary['rate']:.2f}%  |\n",
        "---",
        "## 📋 Detailed Results"
    ]

    for result in results_log:
        status_icon = "✅" if result['passed'] else "❌"
        report_lines.append(f"\n### {status_icon} Test [{result['id']}]: {result['name']}")
        report_lines.append(f"**Question:** `{result['question']}`")
        if not result['passed']:
            report_lines.append(f"**Expected Keywords:** `{result['expected']}`")
            report_lines.append(f"**Actual Result:**")
            actual_result_text = result['actual'].get('final_answer', 'No answer found in result')
            report_lines.append(f"```\n{actual_result_text}\n```")

    # --- Save the Report File ---
    report_content = "\n".join(report_lines)
    output_dir = "test_result"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created directory: {output_dir}")
        
    file_path = os.path.join(output_dir, "test_results.md")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(report_content)
    
    print(f"\n✅ Test report saved successfully to '{file_path}'")

def run_tests():
    """Iterates through test cases, runs the pipeline, and reports results."""
    results_log = []
    passed_count = 0
    total_count = len(TEST_CASES)

    print("--- 🚀 STARTING TEST SUITE 🚀 ---")

    for test in TEST_CASES:
        print("\n" + "="*50)
        print(f"Executing Test [{test['id']}] - {test['name']}")
        print(f"Question: {test['question']}")
        print("="*50)
        
        # FIX: Call run_full_pipeline with the correct arguments for the current main.py
        result_dict = run_full_pipeline(test['question'], test_id=test['id'])
        
        # The text to check is in the 'final_answer' key
        actual_answer = result_dict.get("final_answer", "")
        
        # Ensure actual_answer is a string before calling .lower()
        if not isinstance(actual_answer, str):
            actual_answer = str(actual_answer)
            
        passed = all(keyword.lower() in actual_answer.lower() for keyword in test['expected_keywords'])
        
        log_entry = {
            "id": test['id'],
            "name": test['name'],
            "question": test['question'],
            "passed": passed,
            "expected": test['expected_keywords'],
            "actual": result_dict # Log the full dictionary for better debugging
        }
        results_log.append(log_entry)
        
        if passed:
            passed_count += 1
            print(f"✅ RESULT: [PASS]")
        else:
            print(f"❌ RESULT: [FAIL]")
            print(f"   Expected keywords: {test['expected_keywords']}")
            # Display the relevant part of the result for the failure message
            print(f"   Actual answer: {result_dict.get('final_answer', 'No answer found in result')}")
    
    # --- Final Summary ---
    failed_count = total_count - passed_count
    success_rate = (passed_count / total_count) * 100 if total_count > 0 else 0
    summary = {
        "total": total_count,
        "passed": passed_count,
        "failed": failed_count,
        "rate": success_rate
    }
    
    print("\n" + "="*50)
    print("--- 📊 TEST SUITE SUMMARY 📊 ---")
    print(f"Total Tests: {summary['total']}")
    print(f"Tests Passed: {summary['passed']}")
    print(f"Tests Failed: {summary['failed']}")
    print(f"Success Rate: {summary['rate']:.2f}%")
    print("="*50)

    # Generate and save the final report
    generate_and_save_report(results_log, summary)

if __name__ == "__main__":
    run_tests()