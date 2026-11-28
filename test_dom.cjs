try { module.exports = require('jsdom'); }
catch (error) {
  // Support the existing local development installation as well as npm install.
  if (error.code !== 'MODULE_NOT_FOUND') throw error;
  module.exports = require('../.i18n-tools/node_modules/jsdom');
}
