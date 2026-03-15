# sqltestrunner.py

import os
from datetime import datetime
import json

# Import the main pipeline function from your application
from main import run_full_pipeline

# --- TEST CASES for the 'classicmodels' MySQL Database ---
# This test suite is designed specifically for the schema and data
# found in the 'mysqlsampledatabase.sql' file.
TEST_CASES = [
    {
        "id": "T01", 
        "name": "Simple Count", 
        "question": "How many customers are there in total?", 
        "expected_keywords": ["122"]
    },
    {
        "id": "T02", 
        "name": "Simple List", 
        "question": "List all the product lines.", 
        "expected_keywords": ["Classic Cars", "Motorcycles", "Planes", "Ships"]
    },
    {
        "id": "T03", 
        "name": "Simple Aggregation", 
        "question": "What is the total value of all payments made?", 
        "expected_keywords": ["8853839"]
    },
    {
        "id": "T04", 
        "name": "Single Join with Filter", 
        "question": "What are the names of the products in the 'Classic Cars' product line?", 
        "expected_keywords": ["1952 Alpine Renault", "1968 Ford Mustang", "2001 Ferrari Enzo"]
    },
    {
        "id": "T05", 
        "name": "Multi-Join with Filter", 
        "question": "List the full names of employees who work in the London office.", 
        "expected_keywords": ["Larry Bott", "Barry Jones"]
    },
    {
        "id": "T06", 
        "name": "Date-based Aggregation", 
        "question": "How many orders were placed in each month during 2004?", 
        "expected_keywords": ["2004-01", "2004-02", "2004-03", "2004-11", "2004-12"]
    },
    {
        "id": "T07", 
        "name": "Complex Logic with HAVING", 
        "question": "Find the customers who have placed more than 7 orders.", 
        "expected_keywords": ["Euro+ Shopping Channel", "Mini Gifts Distributors Ltd."]
    },
    {
        "id": "T08", 
        "name": "Ranking with Window Function", 
        "question": "Who is the top spending customer in each country?", 
        "expected_keywords": ["Mini Gifts Distributors", "Euro+ Shopping Channel", "Australian Collectors"]
    },
    {
        "id": "T09", 
        "name": "NULL Value Handling", 
        "question": "Which customers do not have an assigned sales representative?", 
        "expected_keywords": ["Havel & Zbyszek Co", "Asian Shopping Network", "ANG Resellers"]
    },
    {
        "id": "T10", 
        "name": "Subquery Usage", 
        "question": "List all products that have never been ordered.", 
        "expected_keywords": ["never been ordered", "all products have been ordered", "no products"]
    },
    {
        "id": "T11", 
        "name": "Multiple Aggregations", 
        "question": "For each product line, what is the total number of products and the average MSRP?", 
        "expected_keywords": ["Classic Cars", "Motorcycles", "average MSRP", "total number"]
    },
    {
        "id": "T12", 
        "name": "Case-Insensitive Search", 
        "question": "Find all employees with the last name 'patterson'.", 
        "expected_keywords": ["Mary Patterson", "William Patterson", "Steve Patterson"]
    },
    {
        "id": "T13",
        "name": "CTE and Profit Calculation",
        "question": "What are the top 5 most profitable products?",
        "expected_keywords": ["1992 Ferrari 360 Spider red", "2001 Ferrari Enzo", "1952 Alpine Renault 1300"]
    },
    {
        "id": "T14",
        "name": "Self-Join for Hierarchy",
        "question": "List all employees and the name of their direct manager.",
        "expected_keywords": ["Diane Murphy", "Mary Patterson", "Jeff Firrelli", "Reports to"]
    },
    {
        "id": "T15",
        "name": "Multi-Join Sales Analysis",
        "question": "What was the total sales amount for each sales representative in 2004?",
        "expected_keywords": ["Gerard Hernandez", "Leslie Jennings", "sales total"]
    },
    {
        "id": "T16",
        "name": "Subquery for Existence",
        "question": "List all customers in the USA who have ordered products from the 'Motorcycles' product line.",
        "expected_keywords": ["Mini Gifts Distributors Ltd.", "Signal Gift Stores", "Corporate Gift Ideas Co."]
    },
    {
        "id": "T17",
        "name": "Advanced Ranking and Grouping",
        "question": "For each country, find the customer who has spent the most money and show how much they spent.",
        "expected_keywords": ["Euro+ Shopping Channel", "Mini Gifts Distributors Ltd.", "Danish Wholesale Imports", "top customer"]
    }
]

def generate_and_save_report(results_log, summary):
    """Generates a Markdown report and saves it to a file."""
    
    # --- Build the Markdown String ---
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_lines = [
        f"# Test Suite Report for classicmodels DB",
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
            
            # Check for error first, then final_answer
            actual_result_text = result['actual'].get('error')
            if not actual_result_text:
                 actual_result_text = result['actual'].get('final_answer', 'No answer or error found in result')
            
            report_lines.append(f"```\n{actual_result_text}\n```")
            report_lines.append(f"**Generated SQL:**")
            report_lines.append(f"```sql\n{result['actual'].get('generated_sql', 'No SQL generated.')}\n```")

    # --- Save the Report File ---
    report_content = "\n".join(report_lines)
    output_dir = "test_result"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created directory: {output_dir}")
        
    file_path = os.path.join(output_dir, "mysql_test_results.md")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(report_content)
    
    print(f"\n✅ Test report saved successfully to '{file_path}'")

def run_tests():
    """Iterates through test cases, runs the pipeline, and reports results."""
    results_log = []
    passed_count = 0
    total_count = len(TEST_CASES)

    print("--- 🚀 STARTING MYSQL TEST SUITE 🚀 ---")

    for test in TEST_CASES:
        print("\n" + "="*50)
        print(f"Executing Test [{test['id']}] - {test['name']}")
        print(f"Question: {test['question']}")
        print("="*50)
        
        passed = False
        result_dict = {}
        
        try:
            # Call run_full_pipeline with the correct arguments
            result_dict = run_full_pipeline(test['question'], test_id=test['id'])
            
            # The text to check is in the 'final_answer' key
            actual_answer = result_dict.get("final_answer", "")
            
            # Ensure actual_answer is a string before calling .lower()
            if not isinstance(actual_answer, str):
                actual_answer = str(actual_answer)
            
            # Check if there was an error first
            if result_dict.get("error"):
                passed = False
            else:
                passed = all(keyword.lower() in actual_answer.lower() for keyword in test['expected_keywords'])
        
        except Exception as e:
            print(f"FATAL ERROR during test {test['id']}: {e}")
            passed = False
            result_dict = {"error": f"Test runner encountered a fatal exception: {e}", "final_answer": ""}

        # --- Enhanced Console Logging ---
        print("\n--- TEST LOGS ---")
        print(f"Identified Tables: {result_dict.get('identified_tables', 'N/A')}")
        print(f"Generated SQL:\n{result_dict.get('generated_sql', 'N/A')}")
        print(f"Final Answer: {result_dict.get('final_answer', 'N/A')}")
        if result_dict.get('error'):
            print(f"Error: {result_dict.get('error')}")
        print("--- END LOGS ---\n")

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
            error_msg = result_dict.get('error')
            if error_msg:
                print(f"   Error: {error_msg}")
            else:
                print(f"   Actual answer did not contain all expected keywords.")
    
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
    print("--- 📊 MYSQL TEST SUITE SUMMARY 📊 ---")
    print(f"Total Tests: {summary['total']}")
    print(f"Tests Passed: {summary['passed']}")
    print(f"Tests Failed: {summary['failed']}")
    print(f"Success Rate: {summary['rate']:.2f}%")
    print("="*50)

    # Generate and save the final report
    generate_and_save_report(results_log, summary)

if __name__ == "__main__":
    # Before running, ensure your config.py is pointed to the MySQL database
    # and you have run mysql_schema_extractor.py to generate the schema file.
    run_tests()

