-- Tomorrow's schedule grouped by technician
SELECT t.name AS technician, f.slot, f.customer_name, f.visit_id, f.reason
FROM final_schedule f
JOIN technicians t ON t.id = f.technician_id
WHERE f.visit_date = CURRENT_DATE + INTERVAL '1 day'
ORDER BY t.name, f.slot;

-- How many customers confirmed / cancelled / did not answer today
SELECT response, COUNT(*) FROM call_responses
WHERE created_at::date = CURRENT_DATE
GROUP BY response;
