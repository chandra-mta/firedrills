#!/usr/bin/perl
open MAIL, "|mailx -s '[TEST TEST TEST] occ_red_alert' occ_red_alert\@cfa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of occ_red_alerts (cfa).\n";
close MAIL;
