# Usability pilot (QR-05, VAL-09)

Coordinator: Danish Ahmed. Requirement QR-05 (M1): at least 4 of 5 pilot users shall complete a
booking without help in a scripted trial. Test approach QT-04: five-person booking task observation.

## 1. Setup

- Build: the commit under test is written in the results table header.
- The participant uses the system's only user interface, the interactive API page at
  `http://127.0.0.1:8000/docs`, on the coordinator's laptop.
- Before each session the coordinator runs:
  ```
  python -m app.users.seed
  python -m uvicorn app.main:app
  ```
  and, logged in as `admin@cfbs.local`, creates one facility ("Seminar Room A", capacity 30, no
  approval needed) with operating hours 08:00-20:00 for every weekday
  (`POST /facilities`, then `PUT /facilities/{id}/hours`).
- Participants are students who did not work on CFBS. They are recorded as P1..P5 only; no names
  or personal data are stored.

## 2. Task script (read to the participant, then the coordinator stays silent)

> You are a student. Your email is `student@cfbs.local` and your password is `student-dev-pass`.
> 1. Log in.
> 2. Find the facility "Seminar Room A" and check what is booked there tomorrow.
> 3. Book Seminar Room A for one hour tomorrow, starting at 14:00.
> 4. Check that your booking is in your list of bookings and that you received a notification.

## 3. Measures

| Measure | Definition |
|---|---|
| Completed unaided | Steps 1-3 done with a CONFIRMED booking and no help from the coordinator |
| Time | Minutes from reading the script to the CONFIRMED booking |
| Help requests | Times the participant asked for or needed help (the coordinator gives the smallest hint) |
| Errors | Error responses seen (for example 401, 422) and their cause |
| Comment | The participant's main difficulty, in their words |

Pass criterion: at least 4 of 5 participants complete unaided.

## 4. Results

To be filled in after the sessions.

| Participant | Completed unaided | Time (min) | Help requests | Errors seen | Comment |
|---|---|---|---|---|---|
| P1 | | | | | |
| P2 | | | | | |
| P3 | | | | | |
| P4 | | | | | |
| P5 | | | | | |
