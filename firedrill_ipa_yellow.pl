#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] sot_yellow_alert' sot_yellow_alert\@ipa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of sot_yellow_alert (ipa).\n";
close MAIL;
