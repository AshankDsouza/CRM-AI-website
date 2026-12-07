

1. The assumption I made or the problem found was the ambigous wording of this: "An appeal has to be filed within 180 days of the day we receive the denial letter. Miss that window and the money is gone for good."

I believe/assumed it to mean 180 days from the "denial_date"-- the date the denial was made. The other meaning would be to understand it to mean 180 days since the denial was sent to us which makes no sense since why would it depend on when it was sent to us? 

When working in a company, I would ofcourse reach out to the product manager or engineering manager or whoever was in know of these details and gather this crucial information and make sure it is not hard coded so that it becomes easy to change later. 

2. Priority listing of the claims in the home page. 

In the home page, I have displayed a list of "high-priority" claims that have to be filed ASAP. I have categorised claims as "high-priority" based on if there remains only 60 days or less remaning before the above mentioned window limit is reached and the "money is gone for good". 

I have made the decision to set 60 days as the limit because I believe we should have some bandwidth while not leaving everything to the very last minute. 60 days, I thought, is a ballance between the two. 

When working in a company, I would find out the correct time limit to set it at from the product manager of the CRM tool or by talking to the analysts who will be using this tool. 

3. In the claims table in the claims page, if we have certain claims whose time has expired do we display it, do we not display it or do we display it under another status--Expired?

For right now if analysts want to work on tasks the work queue is whats displayed in the home page. Otherwise, they will have to skim through the claims in the claims page. 

4. What I would do with more time. 

I would make an alert system that would email important managers if a claim only has 15 days before expiring. This would run a cron job on the server that hosts this CRM. 

I would have an analytics page with various graphs and data visualization on the claims and payments. Things like who pays consistently, how our payments have fluctuated over time and so forth. 

