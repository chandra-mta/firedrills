#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] sot_safemode_alert' sot_safemode_alert\@ipa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of sot_safemode_alert (ipa).\n";
close MAIL;
