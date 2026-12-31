# Orders

The store's orders, as a separate app opened from the ISP console (sidebar → **Orders**),
like the Site Builder. Order data comes from the ISP API (`/v1/orders`); this app only
shows and manages it, so order features (refunds, fulfilment, exports) grow here
without touching the console.

Needs commerce on in ISP (`COMMERCE_ENABLED`, on by default); with
`COMMERCE_ENABLED=false` it shows "Commerce is turned off".

```bash
cp .env.example .env
npm install
npm run dev      # http://localhost:4323
npm test
```

**Login.** The console passes its login in the link's `#isp_token=` fragment (never sent
to a server); the app stores it and removes it from the address bar. Opened any other
way, it shows a "sign in through ISP" notice.
