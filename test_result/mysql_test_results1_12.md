# Test Suite Report for classicmodels DB
**Generated on:** 2025-10-22 12:48:38

## 📊 Summary
| Metric         | Value |
|----------------|-------|
| Total Tests    | 12   |
| ✅ Passed      | 7   |
| ❌ Failed      | 5   |
| Success Rate   | 58.33%  |

---
## 📋 Detailed Results

### ✅ Test [T01]: Simple Count
**Question:** `How many customers are there in total?`

### ✅ Test [T02]: Simple List
**Question:** `List all the product lines.`

### ❌ Test [T03]: Simple Aggregation
**Question:** `What is the total value of all payments made?`
**Expected Keywords:** `['8853839']`
**Actual Result:**
```
The total value of all payments made is $8,853,839.23.
```
**Generated SQL:**
```sql
SELECT SUM(amount) AS total_value
FROM payments;
```

### ❌ Test [T04]: Single Join with Filter
**Question:** `What are the names of the products in the 'Classic Cars' product line?`
**Expected Keywords:** `['1952 Alpine Renault', '1968 Ford Mustang', '2001 Ferrari Enzo']`
**Actual Result:**
```
The products in the 'Classic Cars' product line are: 1952 Alpine Renault 1300, 1972 Alfa Romeo GTA, 1962 LanciaA Delta 16V, and many more.
```
**Generated SQL:**
```sql
SELECT productName 
FROM products 
JOIN productlines ON products.productLine = productlines.productLine 
WHERE productlines.productLine = 'Classic Cars';
```

### ✅ Test [T05]: Multi-Join with Filter
**Question:** `List the full names of employees who work in the London office.`

### ❌ Test [T06]: Date-based Aggregation
**Question:** `How many orders were placed in each month during 2004?`
**Expected Keywords:** `['2004-01', '2004-02', '2004-03', '2004-11', '2004-12']`
**Actual Result:**
```
There were 8 orders in January, 11 orders in February, and so on. In total, there were 133 orders placed throughout 2004.
```
**Generated SQL:**
```sql
SELECT EXTRACT(MONTH FROM orderDate) AS month, COUNT(*) AS num_orders
FROM orders
WHERE YEAR(orderDate) = 2004
GROUP BY month;
```

### ✅ Test [T07]: Complex Logic with HAVING
**Question:** `Find the customers who have placed more than 7 orders.`

### ❌ Test [T08]: Ranking with Window Function
**Question:** `Who is the top spending customer in each country?`
**Expected Keywords:** `['Mini Gifts Distributors', 'Euro+ Shopping Channel', 'Australian Collectors']`
**Actual Result:**
```
The top spending customer in each country is Euro+ Shopping Channel in Spain with a total spend of $820,689.54, Mini Gifts Distributors Ltd. in USA with a total spend of $591,827.34, and so on.
```
**Generated SQL:**
```sql
SELECT customers.country, customers.customerName, SUM(orderdetails.priceEach * orderdetails.quantityOrdered) AS totalSpent
FROM customers
JOIN orders ON orders.customerNumber = customers.customerNumber
JOIN orderdetails ON orderdetails.orderNumber = orders.orderNumber
GROUP BY customers.country, customers.customerName
ORDER BY totalSpent DESC;
```

### ✅ Test [T09]: NULL Value Handling
**Question:** `Which customers do not have an assigned sales representative?`

### ❌ Test [T10]: Subquery Usage
**Question:** `List all products that have never been ordered.`
**Expected Keywords:** `['never been ordered', 'all products have been ordered', 'no products']`
**Actual Result:**
```
The products that have never been ordered are: 1985 Toyota Supra.
```
**Generated SQL:**
```sql
SELECT p.productCode, p.productName
FROM products p
LEFT JOIN orderdetails od ON p.productCode = od.productCode
WHERE od.orderNumber IS NULL;
```

### ✅ Test [T11]: Multiple Aggregations
**Question:** `For each product line, what is the total number of products and the average MSRP?`

### ✅ Test [T12]: Case-Insensitive Search
**Question:** `Find all employees with the last name 'patterson'.`