1. in the home page have a claims table display those new claims which are within 180 days from their "denial_date", ie the high priority tasks that the analysts have to work on. 
2. Claims data contains patient information. Treat this data as if it were real.
patient data should be very secure. 
3. make the import button a button that opens a modal dialog instead of using up space. 
4. Get an AI-written summary of a claim's history,
5.  and an AI-written narrative for the dashboard.
6. In single claims page the button "Log activity" should be renamed to something more intuitive like "Submit log". 
7. Expired claims should be get its own new status or something has to be done for claims which were filed before the 180 days window and now have expired. 
8. Adequate testing should be done to test if it works against other LLM models. 
9. Adequate testing should be done on prime business rules like 180 days before 
10. Delete the entire README.md file and only have the part that describes how to get the application started. 
11. Check if initial seeding of data happens correctly. 
12. check if importing of new rows of claims happens correctly. 
13. remove which LLM model was used label, un needed for analysts to work with 


testing of business rules, data security and other business rules, remove notes being added to the LLM call for the claim summary ,
check the API design and see if the status codes returned are correct 

the windows starts from denial_received_date




1. 
"The files come from different hospital systems, and they are not clean. Finding the problems and deciding how to handle them is part of the challenge. Write down what you found and what you decided." -- null handling should be done. 

2. 
"Deadlines matter most; after that, the money still owed" -- sorting should happen based on deadline and then on the amount of money owed as the second criteria.

3. the importing of data should also be done for payments. with the same above input and backend validation. 

4. the importing of accounts and activities should happen automatically when the seeding (seed.py) is done.

5. 
Check that data redaction is happening before sending messages to the LLM. The LLM should not receive any patient data, hospital names, payer names, account ids, claim numbers, payment references, analyst names or calendar dates.

6. Manual testing of i. loading of inital data on a blank database, loading on non-blank database 
                     ii. checking if other LLM models work 
                     iii. 