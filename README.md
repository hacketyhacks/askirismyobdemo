# Ask Iris stand-in

A small Node server that behaves like MYOB's Ask Iris assistant for testing analytics.
It answers questions from the David Mulhall Consulting demo file (1 Dec 2025 to 27 Nov 2026).

```sh
npm start
curl -s localhost:3000/api/iris/ask -H 'content-type: application/json' \
  -d '{"userId":"dave-demo-owner","question":"What is my net profit and margin?"}'
```
