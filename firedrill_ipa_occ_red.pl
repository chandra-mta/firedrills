#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] occ_red_alert' occ_red_alert\@ipa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of occ_red_alerts (ipa).\n";
close MAIL;
