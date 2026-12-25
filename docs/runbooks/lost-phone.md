# A customer lost the phone with the authenticator app

Two-factor sign-in (D-114) has no backup codes. An **owner** in the admin console can turn it off for one account. Whoever then has the password, or can open the mailbox, can sign in, so check first who is asking.

## Check who asks

All of these must be true:

1. The request comes **from the email address of the account**. Answer to that address only, never to another one the person names.
2. The person answers two questions that are not on their website: for example the month they signed up, the plan and how they pay, or two of their tracked questions.
3. You wait **24 hours** after telling the account's address: "Somebody asked us to turn off two-factor sign-in for your Kyro account. If this was not you, reply now."

If anything is wrong, stop, leave it on, and tell the other owners.

## Turn it off

1. Open `/admin?tab=users` and search for the email address.
2. Under the address, open "Lost phone", tick the box, and press "Turn off two-factor".
3. The audit log shows `second_factor.remove`. Every session of the account has ended, and its password no longer works.
4. Tell the customer to use "Forgot password?" (or Google or GitHub), and to turn two-factor sign-in on again with the new phone (Settings, Security & data).

## "Too many codes"

Ten codes in an hour stop the sign-in until the next hour. If the customer did not type them, somebody else has the password: tell them to use "Forgot password?" in the next hour, before those tries are used up. If it goes on, do the checks above and turn two-factor sign-in off; that also cancels the known password.

Never ask for the password or for a code.
