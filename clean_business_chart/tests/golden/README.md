# Test cases from the Power BI visuals

The new charts (`cbc.next`) follow the Clean Business Chart visuals for Power BI. These files are made from the
preview scenarios of those visuals: for every scenario the data and the settings the visual gets, and what the
visual computes from them (its models, the texts in its charts, the title, notes and messages).

- `column/<name>.json`: one test case of the column chart; `column/index.json`: all names and the version of the visual.
- `column/supported.txt`: the test cases the Python column chart already has to match.

The settings keep the names of the Power BI format pane; the Python tests translate them to the parameters of
`cbc.next.ColumnChart`. Positions in pixels are not part of the test cases: the gallery compares the pictures.

The files are made in the (private) repository of the visuals with `npm run golden -- --out=<this folder>/column`.
After a larger change of the visual they are made again; the differences show up in git, and the failing tests show
what the Python charts still have to follow.
