import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '15s', target: 50 },
    { duration: '30s', target: 200 },
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250'],
  },
};

export default function () {
  const res = http.post('http://127.0.0.1/order/sku-101', null, {
    headers: { Host: 'pulseorder.local' },
  });
  check(res, { 'status is 200': (r) => r.status === 200 });
}
