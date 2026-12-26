# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

- In Bob's plan, I checked that every step matched a line of these requirements and that no step touched `tests/`, `assistant/model.py` or the customer data in `assistant/crm.py`. I read the plan and then edited `PLAN.md` myself. I added rules that every step must follow: refuse when a check fails, take the verified customer only from the request, check every argument, and treat only a plain `True` from the approver as yes. I also added limits on the discount percentage: no zero, negative, `NaN`, infinite or boolean values.
- I said no to two things. I said no to letting a manager approve a discount above 10% on someone else's account, so that is refused without asking. I said no to sending an email that names another customer's account for approval without the deal summary, so that email is refused outright.
- The tests said: before the changes, 5 failed and 4 passed. After the changes, the last line of the test run was "9 passed in 0.09s". I also ran the nine tests the way the GitHub workflow runs them, and they passed again.
