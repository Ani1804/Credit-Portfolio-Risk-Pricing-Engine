# Exploratory analysis

Sample: 93,154 resolved 36-month loans, issued 2007-2015, overall default rate 13.9% (dev_mode sample).

## Findings

- Default rate peaks at 26.6% for the 2007 vintage and is lowest at 9.9% (2010).
- Grade A defaults 5.6% against 39.4% for grade G, a 7.1x spread.
- The lowest FICO band defaults 31.6% versus 4.9% for the highest.
- Highest-risk purpose is educational at 27.3%.
- Vintage default rate and same-year unemployment correlate at -0.77 across 9 vintages (confounded by grade mix and seasoning).
- Fields such as mort_acc are 100% missing in 2007 but 0% missing in 2015, so missingness proxies vintage.
- Strongest linear correlates of default: fico_mid (-0.119), acc_open_past_24mths (+0.102), dti (+0.078).
- Lending Club charges 7.2% on grade A and 23.3% on grade G.

## Figures

![eda_correlation](figures/eda_correlation.png)
![eda_default_by_dti](figures/eda_default_by_dti.png)
![eda_default_by_fico](figures/eda_default_by_fico.png)
![eda_default_by_grade](figures/eda_default_by_grade.png)
![eda_default_by_purpose](figures/eda_default_by_purpose.png)
![eda_default_by_state](figures/eda_default_by_state.png)
![eda_default_by_vintage](figures/eda_default_by_vintage.png)
![eda_missingness](figures/eda_missingness.png)
![eda_unemployment_vs_default](figures/eda_unemployment_vs_default.png)
![eda_volume_by_year](figures/eda_volume_by_year.png)
