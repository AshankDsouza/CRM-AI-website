

We are building a CRM website in React and FastAPI and SQLite. 

1. Login/signin page
2. Import claim files (So, we have the claim tables data in data/claims.csv . I want to have a PUT REST API call that creates/updates a claim in the claim table. ) The frontend should have an upload button to upload a csv file and each csv can have mupltiple rows representing multiple claims. All of these have to be either be created fresh if it does not already exist or it has to be updated. 
3. We need a dedicated page only for claim management. For now, lets cut and paste Claims table from the home page to this page. Have a horizontal navbar where we are able to navigate to this page. 
4. The claims page should by default display only claims with status = "New". There should be a filter for this at the top right side of the table header. And it should be ordered by priority: the top should have the oldest and hence the ones with most priority and the bottom should have the newest and least priority. This should be based on the field "denial_date". And this field should also be one the columns of the table.    
5. There should be page for managing a single claim. Details in central_prompt_instructions.md.



