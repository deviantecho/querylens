# Dataset attribution

These CSVs are derived evaluation subsets, not QueryLens-generated original retail data.

- **uci-orders.csv**: Daqing Chen (2015), Online Retail, UCI Machine Learning Repository, https://doi.org/10.24432/C5BW33; https://archive.ics.uci.edu/dataset/352/online+retail; Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/. Adapted by aggregating lines, selecting invoices, replacing customer identifiers/names and mapping countries/statuses. Raw cancellations are not linked to original invoices as refunds.
- **chinook-orders.csv**: Luis Rocha, Chinook Database, https://github.com/lerocha/chinook-database, revision 7f67772503d71ba90f19283c38e93923addb43fa. MIT permission notice retained in CHINOOK-LICENSE.md. Adapted from invoices/customer countries with anonymous fixture labels.
- **northwind-orders.csv**: Northwind SQLite3 by JP White, based on Microsoft's fictional Northwind sample, https://github.com/jpwhite3/northwind-SQLite3, revision 4f56e7f5906dfd23b25244c5bfe8fb5da6402efd. MIT permission notice retained in NORTHWIND-LICENSE.txt. Adapted by aggregating shipped order lines after discounts and before freight, selecting orders and replacing customer identifiers/names.

See `../../benchmarks/datasets.json` for source/derived checksums, exact subset rules and assumptions. There is one real transactional source and two fictional sample sources. Original schemas are normalized to the same QueryLens schema; these files do not establish arbitrary-schema generalization. Currency/default refund placeholders are declared assumptions, not newly measured business facts.
