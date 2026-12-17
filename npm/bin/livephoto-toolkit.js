#!/usr/bin/env node
'use strict';

/**
 * npm wrapper for the livephoto-toolkit Python CLI.
 *
 * The actual inspection logic lives in the Python package (pure stdlib,
 * runs locally, never uploads files). This wrapper only finds a way to
 * run it, in order:
 *
 *   1. `livephoto-toolkit` already on PATH
 *   2. `python3 -m livephoto_toolkit`
 *   3. the package's CLI entry point via `python3 -c ...`
 *      (covers Python releases without a __main__ module)
 *   4. `python3 -m pip install --user livephoto-toolkit==<version>`,
 *      then retry 1-3 (plus ~/.local/bin, which may not be on PATH)
 *
 * Arguments, stdio, and the exit code are forwarded unchanged.
 * Set LIVEPHOTO_TOOLKIT_NO_AUTO_INSTALL=1 to skip step 4.
 *
 * Requires Python 3.10+ on the machine.
 */

const { spawnSync } = require('child_process');
const os = require('os');
const path = require('path');

const VERSION = require('../package.json').version;
const args = process.argv.slice(2);

const PYTHON = process.env.LIVEPHOTO_TOOLKIT_PYTHON || 'python3';

// Candidate command lines that run the CLI, before user arguments.
// Each is probed with --version first, so a missing interpreter/module
// is never mistaken for a real inspection result (both can exit 1).
function candidates() {
  return [
    ['livephoto-toolkit', []],
    [PYTHON, ['-m', 'livephoto_toolkit']],
    [
      PYTHON,
      [
        '-c',
        'import sys; from livephoto_toolkit.cli import main; sys.exit(main())',
      ],
    ],
    [path.join(os.homedir(), '.local', 'bin', 'livephoto-toolkit'), []],
  ];
}

function probe(command, prefix) {
  const result = spawnSync(command, [...prefix, '--version'], {
    stdio: 'ignore',
  });
  return !result.error && result.status === 0;
}

function run(command, prefix) {
  const result = spawnSync(command, [...prefix, ...args], {
    stdio: 'inherit',
  });
  if (result.error) {
    console.error(`livephoto-toolkit: failed to run ${command}: ${result.error.message}`);
    process.exit(1);
  }
  if (result.signal) {
    // Mirror the child's death-by-signal for the calling shell/CI.
    process.kill(process.pid, result.signal);
    process.exit(1);
  }
  process.exit(result.status === null ? 1 : result.status);
}

function tryCandidates() {
  for (const [command, prefix] of candidates()) {
    if (probe(command, prefix)) {
      run(command, prefix); // never returns
    }
  }
  return false;
}

tryCandidates();

if (process.env.LIVEPHOTO_TOOLKIT_NO_AUTO_INSTALL) {
  console.error(
    'livephoto-toolkit: Python package not found and auto-install is disabled.\n' +
      'Install it with: pip install livephoto-toolkit  (requires Python 3.10+)'
  );
  process.exit(1);
}

console.error(
  `livephoto-toolkit: Python package not found; installing ` +
    `livephoto-toolkit==${VERSION} with pip --user ...`
);
const install = spawnSync(
  PYTHON,
  ['-m', 'pip', 'install', '--user', `livephoto-toolkit==${VERSION}`],
  { stdio: 'inherit' }
);

if (!install.error && install.status === 0) {
  tryCandidates();
}

console.error(
  'livephoto-toolkit: could not run the Python CLI.\n' +
    'This npm package is a thin wrapper and needs Python 3.10+ with the ' +
    'livephoto-toolkit package installed:\n' +
    '  pip install livephoto-toolkit\n' +
    '(On externally-managed Python installs, use pipx or a virtualenv instead.)'
);
process.exit(1);
