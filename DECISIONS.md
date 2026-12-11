# Decisions

## 1. When the 180-day appeal window starts

The assumption I made, or the problem I found, was the ambiguous wording of this:

> An appeal has to be filed within 180 days of the day we receive the denial letter. Miss that window and the money is gone for good.

I believe/assumed it to mean 180 days from the `denial_received_date`: the date the denial was received. The other meaning would be 180 days from when the denial was made (denial_date), which makes no sense.

When working in a company, I would of course reach out to the product manager, engineering manager, or whoever knows these details, gather this crucial information, and make sure it is not hard-coded so that it is easy to change later.


## 2. How to handle files that are not clean

There were a lot of data anamolies in the data files like:
i. duplicate claims
ii. duplicate payments
iii. claims have denial date before service date which is a major business rule violation 
iv. claims which have no denial date
v. claims and payments have inconsistent date formats
vi. claims has two row with blank payer name
vii. incosistent amount formatting 

The way I would handle this would be to have it caught in the frontend input validation first and then as second layer there should be a backend validation which sends a 400 Bad Request response if the data was invalid or inconsistent with some anamoly. 

This way, the analyst can verify and correct the data before it is inserted into the database. 

When working in a company, I would reach out to the Product Manager, Analyststs or whoever knows these details and make the correct fix to incorrect or unclean data as per the company process and practices. 

## 3. Priority listing of claims on the home page

On the home page, I display a list of "high-priority" claims that have to be filed ASAP. A claim is "high-priority" if **60 days or fewer** remain before the window above closes and the "money is gone for good". This is essentially, the work queue that the analysts can pick up. 

I chose 60 days because we should have some breathing room rather than leaving everything to the very last minute. I thought 60 days is a balance between the two.

When working in a company, I would find out the correct limit from the product manager of the CRM tool, or by talking to the analysts who will use it.

## 4. Sorting of claims

I have kept the sorting on the basis of the days left to file the claim, and then based on the amount of money still owed(outstanding amount).

I have decided to do the sorting in the backend because I believe any type of business logic like this should be done in the backend as a best practice as 
i. frontend can be manipulated and changed and 
ii. the business logic kept in the backend helps in reusing business logic acrss multple type of frontends like mobile, web, etc.

## 5. Claims whose appeal window has expired

In the claims table on the Claims page, if some claims' time has expired, do we:

- display them,
- not display them, or
- display them under another status, such as **Expired**?

For now, the analysts' work queue is what is displayed on the home page. Otherwise, they have to look through the claims on the Claims page.

## 6. Claim resends from hospital 

Currently, I have decided to completely trust the hospitals resend claim and to overwrite the old version and so even if the claim was in 'Denied' status, it will be overwritten to the new status with no need to enter reopen reason. This is the only way a claim's status can be changed from 'Denied' to 'New' without entering a reason.

When working in a company, I would reach out to the Product Manager, Analyststs or whoever knows these details and find out if this is the correct way or not. 

## 7. What I would do with more time

- **Expiry alerts:** an alert system that emails the relevant managers when a claim has only 15 days left before expiring. It would run as a cron job on the server that hosts this CRM.
- **IN PROGRESS flag:** flag a claim as taken when an analyts starts working on it, maybe have a separate status for this. This way, another analysts does not pick this up and at best waste time and at worst overwrite or undo the work of the first analyst.
- **Analytics page:** graphs and data visualizations of claims and payments, such as which payers pay consistently and how our payments have fluctuated over time.
- **Audit:** I would add an audit trail of the claims CRM application and everything that changes the state of a claim will be audited as per HIPAA policy. 

## 8. Data protection

I have made sure that none of the claims data or accounts data or payments data is sent to the LLM. All of the LLM calls have IDs, names and details retracted. 

Also, to prevent prompt injection we don't have "denial_reason" or notes as part of the prompt send to the LLM. This is for security reasons. 

## 9. Keeping the ClaimsTable component simple
I decided to keep the ClaimsTable component as a Presentation component and the home page as the container component within the Presentational vs Container component design pattern. This was done to keep the ClaimsTable uncluttered and maintain separation of concerns. The home page handles the filtering and logic, while the ClaimsTable just displays the data it is given. This component is also used on the Claims page, so it is important to keep it simple and reusable.

## 10. Decided to use plain SQL instead of an ORM

This is done to help in readability and understanding of the code. 

