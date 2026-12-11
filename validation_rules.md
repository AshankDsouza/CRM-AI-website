1. payer_name cannot be empty or null. It is a required field in the claims table.
2. denial_date cannot be empty or null. It is a required field in the claims table.
3. denial_received_date cannot be empty or null. It is a required field in the claims table.
4. service_date cannot be empty or null. It is a required field in the claims table.
5. billed_amount cannot be empty or null. It is a required field in the claims table.
6. claim_number cannot be empty or null. It is a required field in the claims table.
7. The denial_received_date cannot be before the denial_date. It is a business rule that the denial_received_date should be on or after the denial_date.
8. The denial_date cannot be before the service_date. It is a business rule that the denial_date should be on or after the service_date.
9. The billed_amount should be a positive number. It is a business rule that the billed_amount should be greater than zero.
10. in the payment PUT/POST request, the account_id should not be empty or null. It is a required field in the payer table.
11. in the payment PUT/POST request, the claim_number should not be empty or null. It is a required field in the claims table.
12. in the payment PUT/POST request, the payment_amount should not be empty or null. It is a required field in the payments table.
13. in the payment PUT/POST request, the payment_date should not be empty or null. It is a required field in the payments table.
14. in the claims PUT/POST request, the expected amount must not exceed billed amount. 
15. all dates should be recieved in the correct format. 
16. in the payment PUT/POST request, the payment date cannot be in the future.
17. in the claims PUT/POST request, the status has to be one of the expected values. 


