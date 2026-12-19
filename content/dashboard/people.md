---
title: "People and sign-in"
weight: 3
type: docs
---

## Sign in

People sign in with a **user name and a password**, or with a **passkey**. Other ways to sign in
can be added later.

- **The first admin** comes from the config (`DASHBOARD_ADMIN_USER`, default `admin`, and
  `DASHBOARD_ADMIN_PASSWORD`). The password is used once, when the database has no users. The admin
  **must change it** at the first sign in, before anything else works.
- **Other users** are made by an admin on the Users page, with a password that the admin types or that the
  dashboard makes. The new person **must change it at the first sign in**. A password that an admin resets works once in the same way.
- **Passkeys** are added by each person on the Account page. A passkey signs in with the fingerprint,
  face or PIN of a device, or with a security key, and it requires that check (user verification). A
  passkey belongs to the host name of `DASHBOARD_ORIGIN`. The password keeps working.

## Passwords

- At least 12 characters, with no other rule about letters or symbols, and no forced rotation.
- Refused: common and leaked passwords (a built-in list, plus the file in `DASHBOARD_PASSWORD_BLOCKLIST`,
  for example a list that you downloaded), the user name, one repeated character, and simple sequences.
- Stored with argon2id.
- After 5 failed sign-ins in a row, the user name is locked for 30 seconds, then twice as long each time, up
  to an hour. Each failure also slows the answer. An address is limited in the same way, more loosely.
  Every failure and lock goes in the audit log. Behind a proxy, set `DASHBOARD_TRUSTED_PROXIES`, or every
  person counts as the proxy.
- A sign in with the wrong user name takes as long as one with a right user name, so the answer does not say which names exist.

## Sessions

A session ends after **30 minutes without use** or **12 hours**, whichever is first
(`DASHBOARD_SESSION_IDLE`, `DASHBOARD_SESSION_MAX`). Sessions are in the database. The cookie is `HttpOnly`,
`Secure` and `SameSite=Strict`, every form carries a token, and a request from another site is refused.
Changing a password ends the other sessions of that user. An admin can end the sessions of a user, and
a person can sign out everywhere on the Account page.

## Roles

| Role | Can |
| --- | --- |
| viewer | See everything |
| operator | Also change features, operations, the log level, silences, and send the other actions |
| admin | Also manage users, revoke tokens and keys, and change limits |

The dashboard always keeps one enabled admin: the last one cannot be demoted, disabled or deleted.
Whatever the role, an action works only if the token of the kernel has the scope for it. Otherwise the kernel answers 403, and you see that answer.

## A lost password

An admin resets the password of any user on the Users page. If no admin can sign in, run this on the machine
that runs the dashboard, with the same environment (`DATABASE_URL` and the rest):

```sh
dashboard reset-admin            # the user in DASHBOARD_ADMIN_USER
dashboard reset-admin alice      # or any user. It is made an enabled admin, and created if it does not exist
```

It prints a one-time password and ends the sessions of that user.
