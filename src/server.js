import './instrumentation/amplitude.js';
import http from 'node:http';
import { track } from '@amplitude/analytics-node';
import { company } from './data.js';
import { answer } from './iris.js';

const PORT = Number(process.env.PORT || 3000);

function readJson(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => (body += chunk));
    req.on('end', () => {
      try {
        resolve(body ? JSON.parse(body) : {});
      } catch (err) {
        reject(err);
      }
    });
  });
}

const server = http.createServer(async (req, res) => {
  if (req.method === 'POST' && req.url === '/api/iris/ask') {
    try {
      const { userId, question } = await readJson(req);
      if (!userId || !question) {
        res.writeHead(400, { 'content-type': 'application/json' });
        return res.end(JSON.stringify({ error: 'userId and question are required' }));
      }
      const started = Date.now();
      const result = answer(question);
      const latencyMs = Date.now() - started;
      track('Iris Question Asked', undefined, { user_id: userId });

      res.writeHead(200, { 'content-type': 'application/json' });
      return res.end(JSON.stringify({ companyId: company.id, latencyMs, ...result }));
    } catch {
      res.writeHead(400, { 'content-type': 'application/json' });
      return res.end(JSON.stringify({ error: 'invalid JSON' }));
    }
  }

  res.writeHead(404, { 'content-type': 'application/json' });
  res.end(JSON.stringify({ error: 'not found' }));
});

server.listen(PORT, () => {
  console.log(`Ask Iris stand-in listening on http://localhost:${PORT}`);
});
