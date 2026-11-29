// Start the service from the environment (auth design, *The service*); a bad setting exits 1 with its message.
import { loadConfig } from './config.ts';
import { createAuthServer } from './server.ts';
import { openStore } from './store.ts';

try {
  const config = loadConfig(process.env);
  const server = createAuthServer(config, openStore(config.db));
  server.on('error', (e) => { console.error(`booklight-auth: ${e.message}`); process.exit(1); });
  server.listen(config.port, config.host, () =>
    console.log(`booklight-auth: listening on ${config.host}:${config.port} base ${config.base} mode ${config.mode}`));
} catch (e) {
  console.error((e as Error).message);
  process.exit(1);
}
