# Vendored libraries

`plotly-cartesian.min.js` is [plotly.js](https://github.com/plotly/plotly.js) v4.3.1, the "cartesian" partial bundle
(scatter, bar, heatmap and related traces), taken unmodified from the `plotly.js-cartesian-dist-min` npm package.
It is licensed under the MIT license (see `LICENSE-plotly.txt`).

It is committed here, rather than loaded from a CDN, so the deployed dashboard has no third-party dependency
and works offline and when `index.html` is opened straight from disk.

To update it: `npm install plotly.js-cartesian-dist-min`, copy `plotly-cartesian.min.js` over this file,
rebuild with `python scripts/build_dashboard.py`, and re-check the dashboard in a browser.
