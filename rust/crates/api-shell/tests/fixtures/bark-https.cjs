const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const directory = process.argv[2];
fs.mkdirSync(directory);
const key = path.join(directory, 'key.pem');
const cert = path.join(directory, 'cert.pem');
execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes',
  '-keyout', key, '-out', cert, '-days', '1', '-subj', '/CN=bark-test.example.com',
  '-addext', 'subjectAltName=DNS:bark-test.example.com',
  '-addext', 'basicConstraints=critical,CA:FALSE',
  '-addext', 'extendedKeyUsage=serverAuth'], { stdio: 'ignore' });

const server = https.createServer({ key: fs.readFileSync(key), cert: fs.readFileSync(cert) }, async (request, response) => {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  const body = JSON.parse(Buffer.concat(chunks));
  process.stdout.write(`${JSON.stringify({ method: request.method, path: request.url, body })}\n`);
  response.setHeader('Content-Type', 'application/json');
  switch (body.device_key) {
    case 'accepted': response.end('{"code":200}'); break;
    case 'rejected': response.writeHead(400).end('{"code":400}'); break;
    case 'mismatch': response.writeHead(400).end('{"code":200}'); break;
    case 'gateway': response.writeHead(502).end('{"code":502}'); break;
    case 'bad-json': response.end('{'); break;
    case 'wrong-success': response.writeHead(201).end('{"code":200}'); break;
    case 'redirect': response.writeHead(307, { Location: '/unexpected' }).end('{"code":307}'); break;
    case 'disconnect': response.destroy(); break;
    case 'timeout': break;
    default: response.writeHead(500).end('{"code":500}');
  }
});
server.listen(0, '127.0.0.1', () => process.stdout.write(`${JSON.stringify({ port: server.address().port })}\n`));
