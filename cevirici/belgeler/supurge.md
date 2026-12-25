# Robot vacuum / mower settings as targets for the rule file
Read 2026-12-25. Tags: [D] documented by vendor/project docs, [S] read in source, [I] inferred.
Repos read (shallow clones): Valetudo 9769b5d (2026-12-15), python-miio 9a00e08 (2026-07-25), python-roborock 66cc5bc (2026-12-13), dreame-vacuum fb5d375 (v2.0.5), open_mower_ros 8677c69 (2026-12-14), plus aioautomower, dorita980, ecovacs-deebot.js, ecovacs-mcp, HA core `dev`, connectedhomeip `master`/v1.x branches. Nothing was tested on a robot.

## 1. Valetudo — open community local interface (replaces cloud on a rooted robot)
https://github.com/Hypfer/Valetudo · Apache-2.0 [S]. Saved sources: /tmp/arastirma/valetudo/ (original tree under backend/, docs/).
Port 80, HTTP, optional basic auth (config `webserver.basicAuth`) [S]. Swagger UI at /swagger/.

### No-go zones
`GET|PUT /api/v2/robot/capabilities/CombinedVirtualRestrictionsCapability`; `GET .../properties` -> `{"supportedRestrictedZoneTypes":["regular","mop"]}` [S]
```json
{"virtualWalls":[{"points":{"pA":{"x":3390,"y":3330},"pB":{"x":3538,"y":3478}}}],
 "restrictedZones":[{"type":"regular","points":{
   "pA":{"x":3175,"y":2670},"pB":{"x":3350,"y":2670},
   "pC":{"x":3350,"y":2925},"pD":{"x":3175,"y":2925}}}]}
```
- Both arrays must be present (else 400). 200 = accepted. PUT REPLACES the whole set: GET first and merge, or existing user zones are lost [S].
- `type`: "regular" (no-go) | "mop" (no-mop; NOT a no-go) [S].
- Units: integer cm. Origin TOP-LEFT, x right, y DOWN ("Everything is int. Coordinates and size are in cm / The origin is found in the top-left corner", ValetudoMap.js) [S]. The OpenAPI type is only `number`; send ints.
- Corner order: A top-left, B top-right, C bottom-right, D bottom-left (y down) [S]. No arbitrary polygon: exactly 4 points.
- No conflict/geometry validation and no lower/upper size check in the router [S].
- The web UI permits saving only when status is `docked` (frontend); the backend does not enforce this [S]. Recommend requiring docked [I].

Per vendor (setVirtualRestrictions) [S]:
| Vendor | Shape actually sent | Count limit in Valetudo | Conversion |
|---|---|---|---|
| Dreame/MOVA/Xiaomi-by-Dreame | ONLY pA and pC -> axis-aligned rectangle; pB,pD ignored | none in source; firmware error code surfaced | mm: X=x*10-32768; Y=-32768-(y-6554)*10 |
| Roborock | 4 free corners -> quad | total vertices <= 68 (wall=2, zone=4), i.e. max 17 zones; else error | mm, floor(): X=x*10; Y=51200-y*10 |
| Viomi | 4 corners | none in source | metres, 4 decimals; needs a parsed map; type is ignored: a "mop" zone would be stored as a normal zone |
| Midea/Eureka | ONLY pA and pC -> axis-aligned rectangle | 10 walls, 10 regular, 10 mop | rounds to 5 cm map pixels, uint16 |
- Dreame: needs a persistent map; firmware code 11 -> "No persistent map exists. Let the robot do a full clean".
- 47 of 48 listed implementations have this capability; exception Roborock/Xiaomi V1. (docs/pages/usage/implementation-overview.md; that page warns that listed != rootable/buyable.)
- Safe geometry for all vendors: axis-aligned rectangles, A..D as above, <=10 zones. Cover the polygon OUTWARD: floor min, ceil max, plus margin (Midea rounds to 5 cm pixels, so snap outward to multiples of 5 cm) [I].
- `yasak_alan` non-rectangular: decompose into covering rectangles (over-blocks). If over the count limit, merge into bounding boxes or refuse; never drop silently [I].
- `izinli_alan`: no native allowed-area. Options [I]: (a) cover the complement of the polygon within map bounds with no-go rectangles, <=10 total and not on dock/robot; (b) ZoneCleaningCapability: tells it where to clean once, does NOT restrict transit, so not a limit.
  Zone cleaning body [S]: `PUT .../ZoneCleaningCapability {"action":"clean","zones":[{"points":{pA..pD}}],"iterations":1}`; zone max: Roborock 5, Midea 5, Viomi 10, 1C 1, other Dreame see /properties.

### Coordinate frame
`GET /api/v2/robot/state/map` gives size (cm), pixelSize (cm), layers (pixel indices), entities (cm; e.g. `robot_position`, `charger_location`; saved zones appear as `no_go_area`) [S].
Rule file metres -> Valetudo cannot be done by scaling alone. A user-confirmed transform (rotation, translation, y flip) is needed, e.g. from 2+ known points; the frame may change after map reset/remap [I]. A non-multiple-of-90 rotation breaks axis alignment on Dreame/Midea, so re-cover after transforming [I].
Store map identity/size and re-verify by GET after each PUT; stop trusting it if the map changes [I].
Project's own warning [D]: robots "may sometimes forget where they are and then start driving around not knowing anything about any of the previously configured virtual restrictions. Make sure that they're not the only thing preventing a disaster."

### Time (`saat`)
`GET|PUT /api/v2/robot/capabilities/DoNotDisturbCapability` [S]
`{"enabled":true,"start":{"hour":22,"minute":0},"end":{"hour":8,"minute":0}}` — integers, UTC, one daily window, no weekday.
- UTC per the project's help text; must be converted, and re-sent at DST change (Türkiye: fixed UTC+3, no DST [I]).
- NOT a motion ban [D]: behaviour is vendor-dependent; usual effect is not resuming a clean interrupted by low battery until DND ends; sometimes LEDs/auto-empty. Nothing in docs or source says it stops a running clean or blocks a manual start.
- 1C has no DND.
- Timers `/api/v2/timers` (UTC; body dow 0=Sunday, hour, minute, action, pre_actions): START a clean (full_cleanup / segment_cleanup). There is no "forbidden" timer; at most disable timers falling inside the window [S].
- Real enforcement needs an outside watcher: at window start / on cleaning state `PUT .../BasicControlCapability {"action":"home"}` (or "stop"/"pause") [S for body, I for strategy]; "home" itself is motion.

### Not available
Speed limit: none. FanSpeedControl is suction power, not travel speed — never map hiz_siniri to it [D]. Person distance: none. Joint limit: not applicable. (Obstacle avoidance toggles exist but take no distance.)

## 2. python-miio, python-roborock — community, not official
python-miio: "voluntary, community-driven effort and is not affiliated with any of the companies" [D], GPL-3.0. https://github.com/rytilahti/python-miio
python-roborock: community, Apache-2.0; login with the Roborock account (e-mail code). https://github.com/Python-roborock/python-roborock . Roborock's terms on this were not read.
- python-miio `create_nogo_zone(x1..y4)` sends `save_map [0,x1,y1,x2,y2,x3,y3,x4,y4]`, `create_software_barrier` sends `[1,x1,y1,x2,y2]`; "gen2 only?", needs lab mode `set_lab_status 1` [S]. Note: it passes a flat list while Valetudo passes a list of lists; flat form unverified.
- python-roborock docs/V1_API_COMMANDS.md [D, by community; confirmed there on one model, Saros 20]:
```json
{"data":[[1,25000,26000,27000,26000],[0,30000,31000,31000,31000,31000,30000,30000,30000],[100,0]],"need_retry":1}
```
  type 1 wall, 0 no-go (4 corners), 2 no-mop (not seen on wire), `[100,map_flag]` trailer. Map millimetres. REPLACES the whole set. App wraps in start_edit_map/end_edit_map; `["retry"]` handshake. No dedicated high-level no-go trait; only the raw command SAVE_MAP [S].
  y is up in this frame (Valetudo flips with 51200-y) [S]. Count limit: not documented here (68 vertices is in Valetudo).
- DND: `set_dnd_timer [start_h,start_min,end_h,end_min]`, `close_dnd_timer`; LOCAL time of robot [S, Valetudo comment]. DND actions listed: no auto top-up/resume, quiet voice, dim LED, no auto-empty, no drying [S] — again no motion ban.
- Zoned clean `app_zoned_clean [[x1,y1,x2,y2,iterations]]`: job, not a limit.

## 3. iRobot Roomba — only in app
- No public API: apis.io says iRobot "does not publish a public developer API, SDK, or OpenAPI specification" and quotes iRobot support as "do not have an open API". Secondary source; the iRobot page itself was not found/opened.
- dorita980 (unofficial, "Unofficial iRobot Roomba ... library") has schedule `setWeek`/start/stop but no keep-out-zone setter in README or lib [S]. https://github.com/koalazak/dorita980
- HA integration page documents no keep-out zones. Verdict: do not translate; print app instructions.

## 4. Matter — official standard, no no-go zones
Source: connectedhomeip cluster XML (Apache-2.0). Full CSA spec PDF not opened.
- Service Area 0x0150: absent in v1.2/v1.3 branches, present in v1.4 [S]; RVC device type 0x0074 rev 3 "Add support for the Service Area cluster" (1.4 data model) [S].
- `SelectAreas(0x00, NewAreas: list<uint32>)`, `SkipArea(0x02, SkippedArea: uint32, optional)`. SupportedAreas (max 255; AreaID, MapID, AreaInfo), SelectedAreas: read attributes. Status: 0 Success, 1 UnsupportedArea, 2 InvalidInMode, 3 InvalidSet. Change while running only with feature SELRUN.
- Areas are named by the robot; there are NO coordinates, polygons, or restriction commands [S]. SelectAreas = "where the device is to operate"; nothing in the XML promises no transit through others [I]. Closest use: izinli_alan as whole rooms, PARTIAL.
- RVC Run Mode 0x0054 / Clean Mode 0x0055: ChangeToMode(uint8). RVC Operational State 0x0061: Pause 0x00, Resume 0x03, GoHome 0x80. No time window, speed, or person distance [S]. Time needs an outside watcher (Run Mode to an Idle-tagged mode, or GoHome).

## 5. Home Assistant
- `vacuum` services (dev branch): start, pause, stop, return_to_base, locate, clean_spot, clean_area (`cleaning_area_id`: list of HA areas), set_fan_speed, send_command [S]. NO standard no-go service. `send_command` is a raw per-integration pass-through.
- Roborock integration services: get_maps, set_vacuum_goto_position, set_vacuum_zoned_cleaning, get_vacuum_current_position; no no-go [S].
- For `saat`: HA automation + `vacuum.return_to_base` is a watcher, not a device setting [I].
https://github.com/home-assistant/core/tree/dev/homeassistant/components/vacuum

## 6. Ecovacs / Dreame / Xiaomi
- Ecovacs open platform (official; free-to-read page, AK requires account): https://open.ecovacs.com . States exactly 4 interfaces: device list, clean, recharge, status [D]. Official repo https://github.com/ecovacs-ai/ecovacs-mcp (MIT): `robot/ctl` with {nickName, cmd:"Clean"|"Charge"|"GetWorkState", act}, `robot/deviceList`; act s/r/p/h, go-start/stopGo [S]. No virtual boundary, schedule, speed. The "Skills" tab was empty. Boundary is set in app (line or rectangle, all modes or mop-only) [D] https://help.ecovacs.com/us/support/faq-detail?id=1170 (no limits given).
  Community ecovacs-deebot.js (GPL-3.0): `setMapSubSet {act:"add",mid,type:"vw"|"mw",value:<coords>}` [S]; units/frame/limits not established, so do not implement from this.
- Dreame: no official developer platform found (absence of evidence only). Community https://github.com/Tasshack/dreame-vacuum (MIT): `vacuum_set_restricted_zone` with walls, zones, no_mops; each [x0,y0,x1,y1] rectangle; whole set each time; sends {"vw":{"line","rect","mop"}} [S]. Units mm by comparison with Valetudo [I]. Its docs/services.md came from a stored copy; the file is not in the current default clone.
- Xiaomi: official HA integration ha_xiaomi_home; licence allows only non-commercial use with Home Assistant and explicitly not for developing apps/web services [D] https://github.com/XiaoMi/ha_xiaomi_home . -> Not usable for our product without written permission. Whether MIoT specs expose no-go properties per model: NOT CHECKED (miot-spec.org blocked by this environment's network settings). Virtual walls documented as an app function: https://www.mi.com/global/support/faq/details/KA-483146/

## 7. Mowers
### Husqvarna Automower Connect API — official
https://developer.husqvarnagroup.cloud/apis/automower-connect-api (README tab read in browser; OpenAPI file read through a fetch tool that summarises, cross-checked with aioautomower source).
Base https://api.amc.husqvarna.dev/v1 . Headers: `Authorization: Bearer`, `X-Api-Key`, `Authorization-Provider: husqvarna`, `Content-Type: application/vnd.api+json`. Needs developer account + mower paired in app. Limits: 21,000 requests/week and 120/min per appKey [D]. Full terms of use not read.
- Stay-out zone: ONLY enable/disable an existing one: `PATCH /mowers/{id}/stayOutZones/{stayOutId}` `{"data":{"type":"stayOutZone","id":"<uuid>","attributes":{"enable":true}}}` [D+S]. No geometry, no create. If `dirty` is true, cannot be changed [D]. Zone must be drawn in app first.
- Work area: `PATCH /mowers/{id}/workAreas/{workAreaId}`: `enable`, `cuttingHeight` 0-100 %, `name`... no geometry [D].
- Calendar = ALLOWED mowing windows: `POST /mowers/{id}/calendar` (or `/workAreas/{workAreaId}/calendar` + `workAreaId` in each task for 550 EPOS and Ceora)
  `{"data":{"type":"calendar","attributes":{"tasks":[{"start":300,"duration":360,"monday":true,...,"sunday":false}]}}}`; start 0-1439 min after midnight, duration 1-1440 min, all 7 days required [D]. Local mower time [S, library]. Max task count: not in the schema.
  `saat` -> send the COMPLEMENT of the forbidden window; split at midnight to be safe [I]. Replaces the user's schedule [I]: intersect with the existing one. A manual/API `Start` overrides the schedule [D], so it is not a hard ban. 202 = queued, not executed [D]: read back.
- No speed or person-detection setting in the API [D].
### OpenMower — open source, GPL-3.0
https://github.com/ClemensElflein/open_mower_ros . Real polygons [S]: map JSON `areas:[{"id","properties":{"type":"mow"|"nav"|"obstacle"|"draft","name","active"},"outline":[{"x":..,"y":..},...]}]`, metres, relative to configured GPS datum (OM_DATUM_LAT/LONG). Obstacles are marked occupied in the grid map. MQTT RPC method `map.replace` with params [map] on `<prefix>rpc/request`; REPLACES the entire map including docking stations. yasak_alan -> "obstacle", izinli_alan -> "mow"/"nav". Axis direction (ENU) and RPC envelope not verified.

## Table: product x rule type
Y = device setting via the listed route; P = partial/weaker meaning; W = only by our own external watcher issuing stop/home; A = in app only; - = none/not documented. eklem_siniri is "-" (not applicable) everywhere.
| Product | Route | yasak_alan | izinli_alan | hiz_siniri | insan_mesafesi | saat |
|---|---|---|---|---|---|---|
| Valetudo: Roborock (not V1), Viomi | community local | Y quads [S] | P complement [I] | - | - | P DND + W |
| Valetudo: Dreame/MOVA, Midea/Eureka | community local | Y axis-aligned rects [S] | P complement [I] | - | - | P DND (not 1C) + W |
| Roborock stock | community lib | Y quads, mm [S] | P complement [I] | - | - | P DND + W |
| Dreame stock | community lib | Y rects [S] | P [I] | - | - | P DND + W |
| iRobot | no official API | A | - | - | - | P weekly start times (unofficial) |
| Matter 1.4+ RVC | official standard | - | P whole rooms [S/I] | - | - | W |
| Home Assistant vacuum | open platform | - (raw send_command) | P clean_area [S] | - | - | W |
| Ecovacs | official open platform | A | - | - | - | W |
| Xiaomi stock | official HA integration, non-commercial | A / not checked | not checked | not checked | not checked | not checked |
| Husqvarna | official cloud API | P toggle existing [D] | P toggle work area [D] | - | - | P inverse calendar [D/I] |
| OpenMower | open source | Y polygon [S] | Y polygon [S] | not checked | - | W |

## Could not open / not verified
miot-spec.org (network policy); docs.developer.husqvarnagroup.cloud from shell (same policy; read via the fetch tool instead); iRobot's own support statement; CSA spec PDF; no hardware tests.
