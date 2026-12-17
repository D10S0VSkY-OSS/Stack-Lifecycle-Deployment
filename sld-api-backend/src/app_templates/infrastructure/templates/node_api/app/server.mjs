import { createServer } from "node:http";

const routes = {
  "/": () => ({ message: "Hello from __APP_NAME__" }),
  "/health": () => ({ status: "ok" }),
};

createServer((request, response) => {
  const { pathname } = new URL(request.url, "http://localhost");
  const route = Object.hasOwn(routes, pathname) ? routes[pathname] : undefined;
  response.writeHead(route ? 200 : 404, { "content-type": "application/json" });
  response.end(JSON.stringify(route ? route() : { error: "not found" }));
}).listen(Number(process.env.PORT ?? 8080));
