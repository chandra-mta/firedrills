#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] sot_ace_alert' sot_ace_alert\@cfa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of sot_ace_alert (cfa).\n";
close MAIL;
