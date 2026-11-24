const { defineConfig } = require('cypress');

// The page is served as a static file (npm run serve: web/ on port 8081), without the backend:
// every backend call is replaced by a test double in the spec, so these are unit tests of the page.
module.exports = defineConfig({
  e2e: {
    baseUrl: 'http://127.0.0.1:8081',
    supportFile: false,
    video: false,
  },
  reporter: 'junit',
  reporterOptions: { mochaFile: 'results/frontend-report.xml' },
});
