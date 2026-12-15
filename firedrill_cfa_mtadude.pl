#!/usr/bin/env perl
open MAIL, "|mailx -s '[TEST TEST TEST] mtadude' mtadude\@cfa.harvard.edu";
print MAIL "[TEST TEST TEST]\nThis is a test of mtadude (cfa).\n";
close MAIL;
