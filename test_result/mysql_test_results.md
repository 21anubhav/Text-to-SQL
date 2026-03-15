# Test Suite Report for classicmodels DB
**Generated on:** 2025-10-22 16:16:06

## 📊 Summary
| Metric         | Value |
|----------------|-------|
| Total Tests    | 5   |
| ✅ Passed      | 1   |
| ❌ Failed      | 4   |
| Success Rate   | 20.00%  |

---
## 📋 Detailed Results

### ✅ Test [T13]: CTE and Profit Calculation
**Question:** `What are the top 5 most profitable products?`

### ❌ Test [T14]: Self-Join for Hierarchy
**Question:** `List all employees and the name of their direct manager.`
**Expected Keywords:** `['Diane Murphy', 'Mary Patterson', 'Jeff Firrelli', 'Reports to']`
**Actual Result:**
```
The direct managers are: Murphy, Patterson, Bondur, Bow.
```
**Generated SQL:**
```sql
SELECT e1.lastName AS employee_name, e2.lastName AS manager_name
FROM employees e1
JOIN employees e2 ON e1.reportsTo = e2.employeeNumber;
```

### ❌ Test [T15]: Multi-Join Sales Analysis
**Question:** `What was the total sales amount for each sales representative in 2004?`
**Expected Keywords:** `['Gerard Hernandez', 'Leslie Jennings', 'sales total']`
**Actual Result:**
```
❌ Agent 2 failed to generate a working query after 3 attempts. Last error: Execution failed on sql 'SELECT customers.customerNumber, SUM(orderdetails.quantityOrdered * orderdetails.priceEach) AS total_sales
FROM orders
JOIN orderdetails ON orders.orderNumber = orderdetails.orderNumber
JOIN products ON orderdetails.productCode = products.productCode
WHERE YEAR(orders.orderDate) = 2004
GROUP BY customers.customerNumber;': 1054 (42S22): Unknown column 'customers.customerNumber' in 'field list'
```
**Generated SQL:**
```sql
SELECT customers.customerNumber, SUM(orderdetails.quantityOrdered * orderdetails.priceEach) AS total_sales
FROM orders
JOIN orderdetails ON orders.orderNumber = orderdetails.orderNumber
JOIN products ON orderdetails.productCode = products.productCode
WHERE YEAR(orders.orderDate) = 2004
GROUP BY customers.customerNumber;
```

### ❌ Test [T16]: Subquery for Existence
**Question:** `List all customers in the USA who have ordered products from the 'Motorcycles' product line.`
**Expected Keywords:** `['Mini Gifts Distributors Ltd.', 'Signal Gift Stores', 'Corporate Gift Ideas Co.']`
**Actual Result:**
```
The customers who have ordered products from the 'Motorcycles' product line are: Mini Gifts Distributors Ltd., Mini Wheels Co., Land of Toys Inc., Diecast Classics Inc., and Technics Stores Inc.
```
**Generated SQL:**
```sql
SELECT customers.customerNumber, customers.customerName, orders.orderDate, orderdetails.productCode, products.productName
FROM customers
JOIN orders ON customers.customerNumber = orders.customerNumber
JOIN orderdetails ON orders.orderNumber = orderdetails.orderNumber
JOIN products ON orderdetails.productCode = products.productCode
WHERE customers.country = 'USA' AND products.productLine = 'Motorcycles';
```

### ❌ Test [T17]: Advanced Ranking and Grouping
**Question:** `For each country, find the customer who has spent the most money and show how much they spent.`
**Expected Keywords:** `['Euro+ Shopping Channel', 'Mini Gifts Distributors Ltd.', 'Danish Wholesale Imports', 'top customer']`
**Actual Result:**
```
The customer who has spent the most money in each country is: USA ($1,964,464.46), Spain ($659,384.55), France ($594,357.90), Australia ($340,375.41), New Zealand ($287,340.43), UK ($263,983.18), Italy ($216,156.95), Finland ($177,910.02), Singapore ($162,215.23), Denmark ($133,365.62), Canada ($127,053.08), Germany ($118,965.29), Sweden ($115,722.43), Austria ($115,457.27), Norway ($100,363.69), Japan ($100,061.89), Switzerland ($65,384.17), and Philippines ($51,480.62).
```
**Generated SQL:**
```sql
SELECT c.country, SUM(od.quantityOrdered * p.buyPrice) AS totalSpent
FROM customers c
JOIN orders o ON c.customerNumber = o.customerNumber
JOIN orderdetails od ON o.orderNumber = od.orderNumber
JOIN products p ON od.productCode = p.productCode
GROUP BY c.country
ORDER BY totalSpent DESC;
```