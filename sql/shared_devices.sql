SELECT
    "Device ID",
    COUNT(DISTINCT "Customer") AS customer_count
FROM transactions
GROUP BY "Device ID"
HAVING COUNT(DISTINCT "Customer") > 1;