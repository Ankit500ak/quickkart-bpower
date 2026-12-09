# QuickKart — Real-World Gaps Review

*Senior product review under real-life operating conditions. Every gap below was
verified against the code (models / routers / services / frontend pages) on
2026-12-10 — if a partial version exists it is marked "partial". Items already
flagged in the earlier pass (real payment gateway → Hyperswitch in progress,
live Blinkit/Zepto prices, coupons, reviews/ratings, email/SMS notifications,
forgot password, Alembic migrations) are NOT repeated here.*

## Pehle — jo already hai (ye gaps NAHI hain)

- Order splitting per vendor + commission ledger jo paisa-level par reconcile hota hai
- Vendor-driven fulfilment state machine (placed → confirmed → shipped → delivered), parent-order status rollup ke saath
- Vendor apna sub-order cancel kar sakta hai (placed/confirmed se)
- Admin: vendor approval, per-commission manual settle, settlements summary, saare orders/products/categories ka management
- Inventory mein `low_stock_threshold` field + checkout par race-safe stock decrement
- Payment attempts ki poori history, webhook handling, failed-payment retry
- Last-used checkout address save + prefill (address book nahi — neeche dekho)
- Scraper runs ka audit log (`price_fetch_jobs`) + admin freshness panel

---

## 1. Real launch ke liye must-have

1. **Delivery partner system hi nahi hai** — koi delivery-partner role/model, assignment (manual ya auto), pickup confirmation, ya handoff flow exist nahi karta; vendor seedha "shipped → delivered" daba deta hai. Real life: bina rider ke quick-commerce order ghar tak pahunchta hi nahi — ye poori layer missing hai. **Effort: L**
2. **Customer order cancel hi nahi kar sakta** — orders router mein koi cancel endpoint nahi hai; admin bhi order cancel nahi kar sakta (admin orders read-only hain). Real life: galti se order lagna roz ki baat hai; cancel window (dispatch se pehle) har real app mein hota hai. **Effort: S**
3. **Cancellation par paisa/stock/commission ulta nahi hota** — vendor sub-order cancel kar de to stock wapas nahi badhta, paid order ka refund trigger nahi hota, commission row full amount par unsettled padi rehti hai. Real life: ye feature-gap nahi, money-integrity bug hai — customer ka paisa fasa, vendor ko galat payout ka basis. **Effort: M**
4. **Refund flow exist hi nahi karta** — `payment_status` enum mein `'refunded'` string hai, lekin koi refund endpoint, provider refund call, ya refund accounting kahin nahi hai. Real life: cancelled/damaged/short-delivered order par refund legal aur trust dono ki demand hai. **Effort: M**
5. **Real-time status updates nahi hain** — na WebSocket, na SSE, na frontend mein polling (poore frontend mein ek bhi `setInterval` nahi); customer ko status dekhne ke liye page refresh karna padta hai, vendor ko naye order ka koi alert/sound/queue nahi milta. Real life: "mera order kahan hai" hi quick-commerce ka sabse bada sawal hai. **Effort: M** (polling/SSE se shuru ho sakta hai — **S**)
6. **Delivery fee logic zero hai** — order total sirf items ka jod hai; na delivery charge, na free-delivery threshold, na small-order/handling fee. Real life: Blinkit/Zepto ki economics hi delivery fee par tikti hai; bina iske har order ghata hai. **Effort: S**
7. **Vendor ka store address/pickup location hi nahi hai** — `vendors` table mein store_name hai, address nahi. Real life: rider pickup, delivery radius, aur ETA teeno impossible hain bina vendor location ke. **Effort: S**
8. **Legal pages bilkul nahi hain** — app mein Privacy Policy, Terms, Refund Policy ka koi page/route nahi hai; vendor onboarding mein GSTIN/FSSAI licence field nahi hai. Real life: India mein food bechne par FSSAI + GST registration aur DPDP-mandated privacy policy bina launch hi illegal hai. **Effort: S** (pages) / **M** (vendor compliance fields + verification)
9. **Admin actions ka audit log nahi hai** — vendor approve/reject, commission settle, kisi ke product edit/delete — koi trail nahi ki kis admin ne kab kya kiya (sirf scraper runs log hote hain). Real life: paisa settle karne wala system bina audit trail ke dispute mein andha hai. **Effort: S**
10. **ETA sirf ek static number hai** — har platform row par ek fixed `delivery_eta_minutes` (apna platform = 15 min) stamp hai; order ke baad koi per-order ETA, distance, ya rider-based estimate nahi banta. Real life: customer ko "10 minute" ka vaada order ke baad bhi zinda rehna chahiye, warna vaada sirf listing-page sajawat hai. **Effort: M** (delivery layer ke baad hi sach banega)

## 2. Hona chahiye (important)

11. **Partial: address handling** — last-used ek address save/prefill hota hai, lekin **address book nahi hai**: multiple addresses, Home/Office labels, default address, landmark, delivery instructions — kuch nahi; address fields sirf name/phone/line1/city/pincode hain. Real life: dusra order dusri jagah mangwana roz ki baat hai. **Effort: M**
12. **Partial fulfilment aadha sach hai** — ek vendor cancel kare to baaki sub-orders aage badh sakte hain (partial: structure hai), lekin customer se poora paisa already kata hai aur cancelled hisse ka **partial refund** nahi hota (gap #3/#4 se juda). Real life: 3 mein se 1 vendor fail hona normal hai, poora order fail nahi. **Effort: M**
13. **Item substitution ka koi flow nahi** — item out-of-stock nikle to vendor ke paas "isse badal do" ya customer se poochhne ka koi rasta nahi; seedha cancel. Real life: kirana mein substitution hi fulfilment bachata hai. **Effort: M**
14. **Order edit window nahi hai** — order lagte hi kuch add/remove nahi ho sakta. Real life: "ek cheez bhool gaya" har dusra customer kehta hai; 2-minute edit window support tickets aadhe kar deta hai. **Effort: M**
15. **Vendor payout ka koi schedule/statement nahi** — settle sirf admin ka per-commission manual click hai; na weekly/T+n payout cycle, na vendor ko apna settlement statement/download, `bank_ref` sirf ek label hai. Real life: vendor paise ke hisaab par hi platform par tikta hai. **Effort: M**
16. **Customer ko GST invoice nahi milta** — koi invoice number, PDF, ya tax breakup (GST slab per item) exist nahi karta. Real life: business customers aur expense-claim walon ke liye invoice bina repeat order nahi aata; GST law mein bhi zaroori hai. **Effort: M**
17. **Search sirf exact substring hai** — name/brand par plain `ILIKE`; na typo tolerance ("amul doodh", "bred"), na synonyms (doodh = milk), na Hindi/Hinglish search, na autocomplete suggestions. Real life: aadhe se zyada Bharat Hinglish mein search karta hai — na mile to "product hi nahi hai" samajh kar chala jata hai. **Effort: M**
18. **Low-stock sirf ek field hai, alert nahi** — `low_stock_threshold` store hota hai lekin na vendor dashboard par low-stock list hai, na admin overview mein, na koi alert. Real life: stock khatm hone ke baad pata chalna = lost sale + cancelled orders. **Effort: S**
19. **Price-change history mit jati hai** — `product_prices` mein per (product, platform) sirf EK current row hai, har update usi ko overwrite karta hai. Real life: "kal sasta tha aaj mehenga kyun" aur vendor ke galat price ka dispute bina history ke solve nahi hota; comparison app ke liye price trend khud ek feature hai. **Effort: M**
20. **Perishables par expiry date nahi hai** — Product/Inventory mein koi expiry/batch field nahi. Real life: doodh/bread/anda bina expiry tracking ke bechna food-safety violation hai; expired stock auto-block hona chahiye. **Effort: M**
21. **Bulk product import nahi hai** — vendor ek-ek karke product banata hai; CSV/Excel import ya bulk price update nahi hai. Real life: 500-SKU wala kirana vendor haath se entry kabhi nahi karega — onboarding wahi ruk jayega. **Effort: M**
22. **Support ka koi channel nahi** — na help centre, na order par "issue raise karo" ticket, na vendor-customer chat, na "galat price report karo" (comparison app ke liye khaas zaroori). Real life: kharab doodh aaya to customer kahan jaye — jawab na ho to chargeback aur uninstall. **Effort: M**
23. **Fraud/COD-abuse checks nahi hain** — checkout mein stock/sellable ke alawa koi check nahi: fake COD orders, baar-baar cancel karne wale accounts, velocity limits — kuch nahi. Real life: COD fake order hi chhote marketplace ka sabse bada nuksaan hota hai. **Effort: M**
24. **Admin analytics sirf lifetime totals hain** — overview mein kul counts + kul revenue hai; na din/week ka GMV trend, na top products, na vendor leaderboard, na export. Real life: bina trend ke ops decisions andaz se hote hain. **Effort: M**
25. **Delivery slot / scheduled delivery nahi hai** — sirf ASAP model hai. Real life: "kal subah 7 baje doodh" wala scheduled order kirana ka repeat-revenue hai. **Effort: M**
26. **Scraper ka koi in-app scheduler/queue nahi** — `POST /scraper/run` ek synchronous manual trigger hai; scheduling bahari cron par chhoda hai, retry/backoff nahi. Real life: prices purane hote hi comparison app bekaar hai — freshness khud product hai. **Effort: M**

## 3. Nice-to-have

27. **Partial: favourites** — product card par dil (heart) hai lekin sirf local toggle hai, refresh par gayab; backend favourites/wishlist list nahi hai. **Effort: S**
28. **Reorder / "order again" nahi hai** — order history sirf dekhne ke liye hai; ek click mein pichhla order cart mein nahi banta. Kirana mein 70% orders repeat hote hain. **Effort: S**
29. **Recently viewed nahi hai** — dekhe hue products ki koi list nahi banti. **Effort: S**
30. **Image upload/moderation nahi hai** — vendor image sirf ek URL string hai; na upload, na moderation queue (galat/adult image seedha live). **Effort: M**
31. **COD cash reconciliation nahi hai** — (delivery layer aane ke baad) rider ne kitna cash jama kiya vs kitna hona chahiye, iska hisaab rakhne ki jagah nahi. **Effort: M**
32. **Delivery-partner pay ka structure nahi hai** — per-delivery pay, incentive, partner earnings view — delivery layer ke saath hi aayega. **Effort: M**
33. **Monitoring/alerting repo mein nahi hai** — `/health` endpoint ke alawa na error tracking (Sentry-type), na uptime alert, na structured logging config; DB backup ki bhi koi kahani code/compose mein nahi hai. **Effort: S–M**
34. **Customer phone verify nahi hota** — registration email+password hai, phone optional aur unverified hai; delivery contact ke liye OTP-verified number real apps ki buniyad hai. **Effort: M**

---

---

## Build status — 10 Dec 2026 (gaps build, commits `5c7773b`…`5eb4a7a`)

Har item jo is build mein band hua, uske saamne status hai. Backend test
suite: **165 passed** (build se pehle 104). Frontend production build clean.

| Gap | Status | Kaise band hua |
|---|---|---|
| #1 Delivery partner system | **Closed** | `delivery` role + `deliveries` table; partner pool (accept) YA admin assign — dono flows; pickup → picked_up → out_for_delivery → delivered chain sub-order status ko drive karti hai; customer tracking chain order page par; COD cash collect + admin remit; seed partners `rider@demo.in`, `rider2@demo.in` |
| #2 Customer cancel | **Closed** | `POST /orders/{id}/cancel` + per-sub-order cancel + admin cancel; window = sub-order `placed`/`confirmed` (ship se pehle); UI order detail page par |
| #3 Cancellation reversals | **Closed** | Ek service (`services/cancellation.py`): stock restore + `in_stock` sync, commission zero + `reversed_at` (settled par clawback record), delivery cancel; paisa invariant tests se proven |
| #4 Refunds | **Closed** | `refunds` table + payments-layer `refund()` (Hyperswitch `/refunds`; local test provider instant settle); partial refund per cancelled sub-order; delivery fee sirf full-cancel par; COD = `pending_manual` record; `payment_status='refunded'` asal mein set hota hai |
| #5 Real-time status | **Closed (polling)** | Customer order page 15s polling, terminal state par stop; vendor orders page 20s polling + "new orders" live panel |
| #6 Delivery fee | **Closed** | Flat ₹25, ₹149+ par free (env-configurable); cart/checkout/order har jagah dikhta hai; commission hamesha item totals par hi (fee par nahi) — design choice documented |
| #7 Vendor store address | **Closed** | vendors table par address_line/city/pincode + `/vendor/profile` UI; ETA aur delivery dono is par based |
| #8 Legal pages + GSTIN/FSSAI | **Closed** | `/privacy`, `/terms`, `/refund-policy` (footer-linked, honest demo content); GSTIN (regex) + FSSAI (14-digit) format-validated vendor profile fields |
| #9 Admin audit log | **Closed** | `admin_audit_logs` table; hooks: vendor approve/reject, commission settle, product update/delete, category CRUD, order cancel, delivery assign; `/admin/audit-log` page with filters |
| #10 Per-order ETA | **Closed** | Placement par computed (prep 10 min + pincode/city distance model), order + per-delivery par stored, tracking mein dikhta hai |
| #11 Address book | **Closed** | `user_addresses` CRUD (`/auth/me/addresses`), labels + default, checkout par saved-address picker (`address_id`), `/addresses` page |
| #12 Partial refund | **Closed** | #4 ke saath — ek vendor ka hissa cancel = sirf usi ka refund |
| #17 Search synonyms/fuzzy | **Closed (basic)** | Synonym map (doodh/dudh→milk, dahi→curd, atta→atta/flour, chawal→rice, chai→tea, …) catalog + compare dono mein; exact miss par difflib fuzzy fallback (first-letter/ratio guard ke saath) |
| #18 Low-stock alerts | **Closed** | Vendor panel par low-stock panel + `GET /vendor/low-stock` + admin overview count |
| #19 Price history | **Closed** | `product_price_history` — har price change append-only row (vendor/admin/scraper/seed sab hooks); product page par history list |
| #27 Favourites (server-side) | **Closed** | `favourites` table + API; heart ab account par persist hota hai; `/favourites` page |
| #28 Reorder | **Closed** | `POST /orders/{id}/reorder` — aaj ke price par cart mein, unavailable items skipped-with-reason; orders list + detail dono par button |
| #31 COD reconciliation | **Closed (basic)** | Partner-wise COD held summary admin deliveries page par + per-delivery remit action |

**Ab bhi open (is build ke scope se bahar, jhooth nahi bolenge):**
#13 item substitution, #14 order edit window, #15 payout schedule/statements,
#16 GST invoice, #20 expiry/batch tracking, #21 bulk import, #22 support
tickets, #23 fraud/COD-abuse checks, #24 admin analytics trends, #25 delivery
slots, #26 scraper scheduler, #29 recently viewed, #30 image
upload/moderation, #32 partner pay structure, #33 monitoring/backups,
#34 phone OTP verification. Aur pehle se flagged: live Blinkit/Zepto prices
(Indian connection se collector chalana baki hai), coupons, reviews/ratings,
notifications, forgot password.

## Top 3 — pehle ye banao

1. **Delivery layer (gap #1 + #7 + #10)** — Vendor address, delivery-partner role, assignment, pickup → out-for-delivery → delivered ka asal chain, aur customer ko live tracking view. Wajah: iske bina "shipped/delivered" sirf vendor ke button-dabane wale shabd hain; Ankit ka apna pehla sawal bhi yahi tha, aur quick-commerce ka matlab hi delivery hai.
2. **Cancel + refund + reversal package (gap #2 + #3 + #4 + #12)** — Customer cancel window, aur cancel hote hi stock wapas, commission reverse, paid amount ka refund — ek saath. Wajah: ye feature nahi, paisa-sahee (money-integrity) hai; aaj ki haalat mein ek vendor-cancel customer ka paisa aur vendor ka hisaab dono kharab kar sakta hai, aur evaluator agar cancel daba kar dekhe to yahi sabse pehle pakda jayega.
3. **Real-time status + vendor new-order alert (gap #5)** — SSE ya simple polling se shuru karo. Wajah: sabse sasta (S–M) aur sabse zyada dikhai dene wala sudhaar — delivery layer aur cancel/refund dono ka fayda customer ko tabhi dikhega jab status bina refresh ke badle; vendor ko order bhi tabhi time par milega jab ghanti bajegi.
