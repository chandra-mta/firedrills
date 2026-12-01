#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] sot_safemode_alert' sot_safemode_alert\@cfa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of sot_safemode_alert (cfa).\n";
close MAIL;
