-- Одна запись = один заказ. Все деньги в целых рублях.
WITH buckets AS (
    SELECT substr(order_date,1,7) AS month, channel, count(*) AS orders,
           sum(status='cancelled') AS cancelled,
           sum(status='paid') AS paid,
           sum(CASE WHEN status='paid' THEN gross_rub ELSE 0 END) AS gross,
           sum(refund_rub) AS refunds
    FROM orders
    WHERE order_date >= :start AND order_date < :end
    GROUP BY month, channel
)
SELECT month, channel, orders, cancelled, paid, gross, refunds,
       gross-refunds AS net,
       round(1.0*(gross-refunds)/nullif(paid,0), 2) AS net_per_paid_order
FROM buckets ORDER BY month, channel;
