# Data dictionary

Source: loans.parquet, 2,260,668 rows.

| column | dtype | % missing | description | allowed at origination |
|---|---|---|---|---|
| id | BIGINT | 0.0 |  | no (pricing/outcome/id) |
| loan_amnt | DOUBLE | 0.0 | Requested loan amount (USD) | yes |
| funded_amnt | DOUBLE | 0.0 | Amount funded (USD) | no (pricing/outcome/id) |
| installment | DOUBLE | 0.0 | Monthly payment (USD) | no (pricing/outcome/id) |
| term_months | INTEGER | 0.0 | Loan term in months (parsed from 'term') | yes |
| int_rate | DOUBLE | 0.0 | Lending Club interest rate (fraction) | no (pricing/outcome/id) |
| revol_util | DOUBLE | 0.1 | Revolving utilisation (%) | yes |
| bc_util | DOUBLE | 3.4 |  | yes |
| emp_length | DOUBLE | 6.5 | Years employed (0 = under 1 year, 10 = 10+) | yes |
| issue_d | DATE | 0.0 | Month the loan was funded | yes |
| last_pymnt_d | DATE | 0.1 | Last payment month (outcome) | no (pricing/outcome/id) |
| earliest_cr_line | DATE | 0.0 | Month earliest credit line opened | yes |
| home_ownership | VARCHAR | 0.0 | Home ownership status | yes |
| annual_inc | DOUBLE | 0.0 | Self-reported annual income (USD) | yes |
| verification_status | VARCHAR | 0.0 | Income verification | yes |
| purpose | VARCHAR | 0.0 | Loan purpose | yes |
| addr_state | VARCHAR | 0.0 | Borrower state | yes |
| dti | DOUBLE | 0.1 | Debt-to-income ratio (%) | yes |
| delinq_2yrs | DOUBLE | 0.0 | 30+ day delinquencies in past 2 years | yes |
| fico_range_low | DOUBLE | 0.0 | FICO low bound at origination | yes |
| fico_range_high | DOUBLE | 0.0 | FICO high bound at origination | yes |
| inq_last_6mths | DOUBLE | 0.0 | Credit inquiries in last 6 months | yes |
| mths_since_last_delinq | DOUBLE | 51.2 |  | yes |
| mths_since_last_record | DOUBLE | 84.1 |  | yes |
| open_acc | DOUBLE | 0.0 |  | yes |
| pub_rec | DOUBLE | 0.0 |  | yes |
| revol_bal | DOUBLE | 0.0 |  | yes |
| total_acc | DOUBLE | 0.0 |  | yes |
| initial_list_status | VARCHAR | 0.0 |  | yes |
| application_type | VARCHAR | 0.0 |  | yes |
| mort_acc | DOUBLE | 2.2 |  | yes |
| pub_rec_bankruptcies | DOUBLE | 0.1 |  | yes |
| acc_open_past_24mths | DOUBLE | 2.2 |  | yes |
| num_actv_rev_tl | DOUBLE | 3.1 |  | yes |
| percent_bc_gt_75 | DOUBLE | 3.3 |  | yes |
| tot_cur_bal | DOUBLE | 3.1 |  | yes |
| total_rev_hi_lim | DOUBLE | 3.1 |  | yes |
| avg_cur_bal | DOUBLE | 3.1 |  | yes |
| num_tl_90g_dpd_24m | DOUBLE | 3.1 |  | yes |
| mo_sin_old_rev_tl_op | DOUBLE | 3.1 |  | yes |
| mo_sin_rcnt_tl | DOUBLE | 3.1 |  | yes |
| grade | VARCHAR | 0.0 | LC grade | no (pricing/outcome/id) |
| sub_grade | VARCHAR | 0.0 | LC sub-grade | no (pricing/outcome/id) |
| loan_status | VARCHAR | 0.0 | Current loan status (outcome) | no (pricing/outcome/id) |
| total_rec_prncp | DOUBLE | 0.0 | Principal received to date (outcome) | no (pricing/outcome/id) |
| total_rec_int | DOUBLE | 0.0 |  | no (pricing/outcome/id) |
| total_pymnt | DOUBLE | 0.0 | Total payments received (outcome) | no (pricing/outcome/id) |
| recoveries | DOUBLE | 0.0 | Post charge-off recoveries (outcome) | no (pricing/outcome/id) |
| collection_recovery_fee | DOUBLE | 0.0 | Collection fee on recoveries (outcome) | no (pricing/outcome/id) |
| last_pymnt_amnt | DOUBLE | 0.0 |  | no (pricing/outcome/id) |
| out_prncp | DOUBLE | 0.0 | Outstanding principal at snapshot (outcome) | no (pricing/outcome/id) |
| issue_year | INTEGER | 0.0 |  | yes |
