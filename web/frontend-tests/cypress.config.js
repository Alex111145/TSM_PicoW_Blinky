const { defineConfig } = require('cypress');

// The page is served as a static file (npm run serve: web/ on port 8081), without the backend:
// every backend call is replaced by a test double in the spec, so these are unit tests of the page.
module.exports = defineConfig({
  e2e: {
    baseUrl: 'http://127.0.0.1:8081',
    supportFile: false,
    video: false,
  },
  // spec: one line per test in the console (CI log); junit: report for the merge request, one file per spec
  reporter: 'cypress-multi-reporters',
  reporterOptions: {
    reporterEnabled: 'spec, mocha-junit-reporter',
    mochaJunitReporterReporterOptions: { mochaFile: 'results/frontend-report-[hash].xml' },
  },
});
