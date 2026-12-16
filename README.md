# Firedrills

**Last Updated:** 2026-12-01

This **firedrills** repository contains the scripts for testing automated emails from the chandra MTA team's users to email distribution groups.
These script are built as minimally as possible and are typically run via a scheduled cronjob to replicate automated MTA scripts.

For redundancy, two email services are used with equivalent email distribution lists. The CFA server and distribution lists are associated with Google.
The IPA server and distribution lists are hosted by the OCC and are copies of the distribution lists associated with the CFA mail server. All of these lists are tied to the ALRMNS alert management software service (OpsGenie)

The FST team (fst@ipa.harvard.edu) and/or Mark Zytkovicz (markz@ipa.cfa.harvard.edu) are responsible for maintaining the email lists.
Additionally, the ARLMNS team (David Jones, Jason Araujo, and ken Kohls) should be make aware of our test of the alert schedule. The ARLMNS team previously handled the test emails to the `occ_red_alert@ipa.harvard.edu` list, but this is now handled by MTA.

Standard procedure is to run all fire drills (except for ace alert and mtadude) on the first Friday every month every two months starting in February, so February, April, June, ect. This can be adjusted to different times and different distributions of interests as need arises.

Periodically, we may run the `firedrill_cfa_ace.pl` script to test distribution for the ACE alert list, but this is less frequent.

## Procedure

### Schedule

Typically alerts are tested at the start of the workday on a Friday. The firedrill scripts will automatically send the test emails, they just need to be scheduled into the crontab.

```
# Crontab for mta@boba-v

# Crontab Environment Variables
ENV_FLIGHT=/proj/sot/ska3/flight

#: Firedrills (The first Friday of the month every two months)
#: Firedrills (The first Friday of the month every two months)
15 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_cfa_red.pl
20 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_cfa_yellow.pl
25 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_cfa_safemode.pl
30 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_ipa_red.pl
35 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_ipa_yellow.pl
40 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_ipa_safemode.pl
45 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_ipa_occ_red.pl
50 9 1-7 2,4,6,8,10,12 * [ "$(date +\%u)" -eq 5 ] && /data/mta4/Script/firedrills/firedrill_cfa_replan_alerts.pl
#: Firedrill reminder to sot_yellow_alert (runs every Monday; the script only sends during a firedrill week)
0 9 * * 1 ${ENV_FLIGHT}/bin/skare /data/mta4/Script/firedrills/firedrill_reminder.py
```

`firedrill_reminder.py` builds the notice email (see the example below) by reading the firedrill schedule from the running user's crontab (`crontab -l`), so the crontab is the only place the schedule is defined: change a time, the months, or comment out a line and the next notice follows. It sends one notice per drill day in the coming 7 days and nothing otherwise. Each script's list and email heading come from the `FIREDRILLS` table in the script; scripts not in that table (e.g. `firedrill_cfa_mtadude.pl`) are not announced. Cron fields must be numeric (no `jan`/`fri` names or `@` keywords).

Preview with `--dry-run --date YYYY-MM-DD`; test a schedule without installing it with `--crontab FILE`; send a test to yourself with `--force --to you@cfa.harvard.edu`.

### Inform sot_yellow_alert of Test

To prepare people for the test, inform them by sending an email to the sot_yellow_alert@cfa.harvard.edu google group. This will automatically open an Opsgenie alert as well, but since this alert is meant to be informational, change the priority from P2(High) to P5(informational), mark it as Acked, and Closed so that it’s not kept around as a real alert for everyone. You may also create the notification in Opsgenie directly, btu be sure to mark ALL_USERS as the recipient.

It’s also worthwhile to send a reminder email the day before the test as well as remind people during the 9:00 am standup morning meeting.


### Example Email
TO: sot_yellow_alert@cfa.harvard.edu

Subject: [sot_yellow_alert] MTA alert testing Friday 12/08/23, 9:15 am - 9:50 am

A test of MTA alerts will take place on Friday 12/08/23, starting at 9:15AM EST and finishing at 9:50AM EST.

The following alerts will be issued to the following notification type lists @cfa, @ipa, the occ_red_alert@ipa and replan_alerts@cfa lists:
@cfa
 
9:15AM: sot_red_alert@cfa
9:20AM: sot_yellow_alert@cfa
9:25AM: sot_safemode_alert@cfa
 
@ipa

9:30AM: sot_red_alert@ipa
9:35AM: sot_yellow_alert@ipa
9:40AM: sot_safemode_alert@ipa

OCC/MP

9:45AM: occ_red_alert@ipa
9:50AM: replan_alerts@cfa

All alerts will be prominently marked in the headline and in the description with [TEST TEST TEST] to make clear that the alerts are not real.

Depending on your settings, expect up to 8 email notifications and up to 8 sms notifications:  x two -- because of the direct MTA notifications and ALRMNS notifications -- as well as up to 8 voice notifications from ALRMNS.

Please refer to ALRMNS Web on Chandra TWiki for help in getting your ALRMNS account set up. You may choose to tune into all, or the subset of interest to you.

Please contact:

Scott Wolk with questions regarding MTA mailing/sms lists setup.
David Jones with questions regarding ALRMNS account setup.

Thank you,
Will
