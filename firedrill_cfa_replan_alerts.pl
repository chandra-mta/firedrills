#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] replan_alerts' replan_alerts\@cfa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of replan_alerts (cfa).\n";
close MAIL;
