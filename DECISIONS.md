# Decisions

## 1. When the 180-day appeal window starts

The assumption I made, or the problem I found, was the ambiguous wording of this:

> An appeal has to be filed within 180 days of the day we receive the denial letter. Miss that window and the money is gone for good.

I believe/assumed it to mean 180 days from the `denial_received_date`: the date the denial was received. The other meaning would be 180 days from when the denial was made (denial_date), which makes no sense.

When working in a company, I would of course reach out to the product manager, engineering manager, or whoever knows these details, gather this crucial information, and make sure it is not hard-coded so that it is easy to change later.

## 2. Priority listing of claims on the home page

On the home page, I display a list of "high-priority" claims that have to be filed ASAP. A claim is "high-priority" if **60 days or fewer** remain before the window above closes and the "money is gone for good". This is essentially, the work queue that the analysts can pick up. 

I chose 60 days because we should have some breathing room rather than leaving everything to the very last minute. I thought 60 days is a balance between the two.

When working in a company, I would find out the correct limit from the product manager of the CRM tool, or by talking to the analysts who will use it.

## 3. Claims whose appeal window has expired

In the claims table on the Claims page, if some claims' time has expired, do we:

- display them,
- not display them, or
- display them under another status, such as **Expired**?

For now, the analysts' work queue is what is displayed on the home page. Otherwise, they have to look through the claims on the Claims page.

## 4. What I would do with more time

- **Expiry alerts:** an alert system that emails the relevant managers when a claim has only 15 days left before expiring. It would run as a cron job on the server that hosts this CRM.
- **IN PROGRESS flag:** flag a claim as taken when an analyts starts working on it, maybe have a separate status for this. This way, another analysts does not pick this up and at best waste time and at worst overwrite or undo the work of the first analyst.
- **Analytics page:** graphs and data visualizations of claims and payments, such as which payers pay consistently and how our payments have fluctuated over time.

## 5. Data protection

I have made sure that none of the claims data or accounts data or payments data is sent to the LLM. All of the LLM calls have IDs, names and details retracted. 