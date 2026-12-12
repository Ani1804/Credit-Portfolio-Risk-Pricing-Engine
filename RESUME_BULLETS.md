# Resume bullets

- Built an end-to-end credit risk engine on 2.26M Lending Club loans (PD, LGD, EAD, expected loss, IFRS 9, Basel capital) with leakage-controlled features and out-of-time validation; LightGBM PD model reached test AUC 0.682 (Gini 0.365) and predicted portfolio loss within 3% of realised 2015 losses.
- Designed a RAROC-based pricing and approval policy that identified 75% of loans priced below break-even and improved realised risk-adjusted return from -12.9% to -6.0% versus Lending Club's own approvals; solved break-even APR per loan with a root finder and Basel IRB capital.
- Ran macro stress tests and a Vasicek Monte Carlo credit VaR (loss rate 7.4% to 8.2% under a +6 pp unemployment shock, 99.9% VaR $407.3M), and shipped a static Next.js app whose in-browser pricer runs the trained trees with parity tests against Python.
