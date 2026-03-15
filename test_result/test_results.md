# Test Suite Report
**Generated on:** 2025-10-21 16:22:28

## 📊 Summary
| Metric         | Value |
|----------------|-------|
| Total Tests    | 14   |
| ✅ Passed      | 3   |
| ❌ Failed      | 11   |
| Success Rate   | 21.43%  |

---
## 📋 Detailed Results

### ✅ Test [T01]: Simple Count
**Question:** `How many films are in the database?`

### ❌ Test [T02]: Simple List
**Question:** `List all the film categories.`
**Expected Keywords:** `['Action', 'Comedy', 'Horror', 'Family']`
**Actual Result:**
```
❌ Agent 2 failed to generate a working query after 3 attempts. Last error: Execution failed on sql 'SELECT DISTINCT c.name
FROM public.category c
JOIN public.film f ON c.category_id = f.category_id;': column f.category_id does not exist
LINE 3: JOIN public.film f ON c.category_id = f.category_id;
                                              ^
HINT:  Perhaps you meant to reference the column "c.category_id".

```

### ❌ Test [T03]: Simple Aggregation
**Question:** `What is the total revenue from all rental payments?`
**Expected Keywords:** `['67416']`
**Actual Result:**
```
The total revenue from all rental payments is $67,406.56.
```

### ❌ Test [T04]: Single Join with Filter
**Question:** `What are the titles of the films in the 'Horror' category?`
**Expected Keywords:** `['ALIEN CENTER', 'FRIDAY HOLIDAY', 'SATURDAY LAMBS']`
**Actual Result:**
```
The titles of the films in the 'Horror' category are: ACE GOLDFINGER, AFFAIR PREJUDICE, AIRPORT POLLOCK, ALABAMA DEVIL, ALI FOREVER, ANALYZE HOOSIERS, ANYTHING SAVANNAH, ARABIA DOGMA, ARACHNOPHOBIA ROLLERCOASTER, BEHAVIOR RUNAWAY, BOWFINGER GABLES, CARRIE BUNCH, COMMANDMENTS EXPRESS, DESERT POSEIDON, DRUMS DYNAMITE, EGYPT TENENBAUMS, ELEPHANT TROJAN, FAMILY SWEET, FIDELITY DEVIL, FREDDY STORM, GASLIGHT CRUSADE, HIGH ENCINO, JAPANESE RUN, KARATE MOON, KENTUCKIAN GIANT, LADY STAGE, LOLA AGENT, LOVE SUICIDES, MONTEREY LABYRINTH, MOTIONS DETAILS, PANIC CLUB, PARIS WEEKEND, PATTON INTERVIEW, PULP BEVERLY, REAP UNFAITHFUL, REEF SALUTE, ROCK INSTINCT, ROLLERCOASTER BRINGING, RULES HUMAN, SIMON NORTH, SINNERS ATLANTIS, SLEEPING SUSPECTS, SPIRIT FLINTSTONES, STRANGERS GRAFFITI, STREETCAR INTENTIONS, SWARM GOLD, TARZAN VIDEOTAPE, TEMPLE ATTRACTION, TEXAS WATCH, TRAIN BUNCH.
```

### ❌ Test [T05]: Multi-Join with Complex Filter
**Question:** `What are the top 5 most rented films for customers in Canada?`
**Expected Keywords:** `['BUCKET BROTHERHOOD', 'ROCKETEER MOTHER', 'FORWARD TEMPLE']`
**Actual Result:**
```
The top 5 most rented films for customers in Canada are VIDEOTAPE ARSENIC, HANKY OCTOBER, PULP BEVERLY, BLACKOUT PRIVATE, and TELEGRAPH VOYAGE.
```

### ❌ Test [T06]: Date-based Aggregation
**Question:** `How many rentals occurred each month in 2005?`
**Expected Keywords:** `['2005-05', '2005-06', '2005-07', '2005-08']`
**Actual Result:**
```
The query ran successfully but returned no results.
```

### ✅ Test [T07]: Complex Logic with HAVING
**Question:** `Find the full names of customers who have rented more than 35 films.`

### ❌ Test [T08]: Ranking with Window Function
**Question:** `Who is the top customer (by total payment amount) for each store?`
**Expected Keywords:** `['KARL SEAL', 'MARION SNYDER']`
**Actual Result:**
```
The top customer by total payment amount for each store is: For Store 1, it's customer 148 with a total payment of $216.54; For Store 2, it's customer 526 with a total payment of $221.55.
```

### ✅ Test [T09]: Time-Series with Window Function
**Question:** `What is the month-over-month rental growth percentage for the year 2005?`

### ❌ Test [T10]: Case-Insensitive Search
**Question:** `Find all actors with the last name 'GUINESS'.`
**Expected Keywords:** `['PENELOPE', 'WHOOPI', 'JENNIFER']`
**Actual Result:**
```
There are two actors with the last name 'GUINESS': PENELOPE and SEAN.
```

### ❌ Test [T11]: NULL Value Handling
**Question:** `List all rentals that have not yet been returned.`
**Expected Keywords:** `['return_date is NULL', 'not yet returned']`
**Actual Result:**
```
Here are all rentals that have not yet been returned.
```

### ❌ Test [T12]: Subquery Usage
**Question:** `Find all films that have never been rented.`
**Expected Keywords:** `['no films', 'never been rented', 'all films have been rented']`
**Actual Result:**
```
It seems like you're looking at a dataset of movie titles and their corresponding genres. I'd be happy to help you explore this data further! Would you like me to generate some charts or provide more insights about the movies?
```

### ❌ Test [T13]: Multiple Aggregations
**Question:** `For each film category, find the number of films, the average rental duration, and the total number of times films in that category have been rented.`
**Expected Keywords:** `['Sports', 'Music', 'Games', 'average']`
**Actual Result:**
```
❌ Agent 2 failed to generate a working query after 3 attempts. Last error: Execution failed on sql 'SELECT c.name AS category_name, COUNT(f.film_id) AS num_films, AVG(r.rental_duration) AS avg_rental_duration, SUM(r.rental_duration) AS total_rentals
FROM film f
JOIN inventory i ON f.inventory_id = i.inventory_id
JOIN rental r ON i.rental_id = r.rental_id
JOIN film_category fc ON f.film_id = fc.film_id
JOIN category c ON fc.category_id = c.category_id
GROUP BY c.name;': column f.inventory_id does not exist
LINE 3: JOIN inventory i ON f.inventory_id = i.inventory_id
                            ^
HINT:  Perhaps you meant to reference the column "i.inventory_id".

```

### ❌ Test [T14]: CTE Usage
**Question:** `What is the average time between rentals for customers who have rented more than 20 times?`
**Expected Keywords:** `['average', 'time', 'days']`
**Actual Result:**
```
❌ Agent 2 failed to generate a working query after 3 attempts. Last error: Execution failed on sql 'SELECT AVG(DATEDIFF(previous_rental_period, rental_period)) AS avg_time_between_rentals
FROM (
    SELECT customer_id, rental_date AS rental_period, LAG(rental_date) OVER (PARTITION BY customer_id ORDER BY rental_date) AS previous_rental_period
    FROM payment
    WHERE customer_id IN (SELECT customer_id FROM payment GROUP BY customer_id HAVING COUNT(*) > 20)
) AS subquery;': column "rental_date" does not exist
LINE 3:     SELECT customer_id, rental_date AS rental_period, LAG(re...
                                ^

```