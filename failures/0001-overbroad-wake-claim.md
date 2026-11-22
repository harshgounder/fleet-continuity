# A wake claim exceeded the test

The first README said ordinary replies never start a model turn. The tested feature was persistence of replies in a standalone CLI. Neither model integration had been exercised, so that statement could mislead a reader evaluating the overall fleet.

Review caught the mismatch. The README now describes the exact scope. The state record marks live routes as not connected. Each real integration will need an observed reply on the correct seat and an explicit wake check before its status changes.
