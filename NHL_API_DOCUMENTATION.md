# NHL API Documentation

This document serves as an unofficial reference for the NHL APIs. Corrections and/or suggestions are welcome.

Please note that there appears to be two primary sources for official NHL APIs:
- `api-web.nhle.com` (Web API)
- `api.nhle.com/stats/rest` (Stats API)

This document is broken into distinct sections detailing each API.

## Table of Contents

- [NHL Web API (api-web.nhle.com)](#nhl-web-api)
- [NHL Stats API (api.nhle.com/stats/rest)](#nhl-stats-api)

---

## NHL Web API

Base URL: `https://api-web.nhle.com/`

### Player Information

#### Get Game Log
- **Endpoint**: `/v1/player/{player}/game-log/{season}/{game-type}`
- **Method**: GET
- **Parameters**:
  - `player` (int) - Player ID
  - `season` (int) - Season in YYYYYYYY format
  - `game-type` (int) - Game type (2 for regular season, 3 for playoffs)
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/player/8478402/game-log/20232024/2"`

#### Get Specific Player Info
- **Endpoint**: `/v1/player/{player}/landing`
- **Method**: GET
- **Parameters**:
  - `player` (int) - Player ID
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/player/8478402/landing"`

#### Get Game Log As of Now
- **Endpoint**: `/v1/player/{player}/game-log/now`
- **Method**: GET
- **Parameters**:
  - `player` (int) - Player ID
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/player/8478402/game-log/now"`

### Skaters

#### Get Current Skater Stats Leaders
- **Endpoint**: `/v1/skater-stats-leaders/current`
- **Method**: GET
- **Query Parameters**:
  - `categories` (string) - Optional
  - `limit` (int) - Optional (Note: a limit of -1 will return all results)
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/skater-stats-leaders/current?categories=goals&limit=5"`

#### Get Skater Stats Leaders for a Specific Season and Game Type
- **Endpoint**: `/v1/skater-stats-leaders/{season}/{game-type}`
- **Method**: GET
- **Parameters**:
  - `season` (int) - Season in YYYYYYYY format
  - `game-type` (int) - Game type (2 for regular season, 3 for playoffs)
- **Query Parameters**:
  - `categories` (string) - Optional
  - `limit` (int) - Optional
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/skater-stats-leaders/20222023/2?categories=assists&limit=3"`

### Goalies

#### Get Current Goalie Stats Leaders
- **Endpoint**: `/v1/goalie-stats-leaders/current`
- **Method**: GET
- **Query Parameters**:
  - `categories` (string) - Optional
  - `limit` (int) - Optional
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/goalie-stats-leaders/current?categories=wins&limit=5"`

#### Get Goalie Stats Leaders by Season
- **Endpoint**: `/v1/goalie-stats-leaders/{season}/{game-type}`
- **Method**: GET
- **Parameters**:
  - `season` (int) - Season in YYYYYYYY format
  - `game-type` (int) - Game type (2 for regular season, 3 for playoffs)
- **Query Parameters**:
  - `categories` (string) - Optional
  - `limit` (int) - Optional
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/goalie-stats-leaders/20232024/2?categories=wins&limit=3"`

### Team Information

#### Get Standings
- **Endpoint**: `/v1/standings/now`
- **Method**: GET
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/standings/now"`

#### Get Standings by Date
- **Endpoint**: `/v1/standings/{date}`
- **Method**: GET
- **Parameters**:
  - `date` (string) - Date in YYYY-MM-DD format
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/standings/2023-11-10"`

#### Get Club Stats Now
- **Endpoint**: `/v1/club-stats/{team}/now`
- **Method**: GET
- **Parameters**:
  - `team` (string) - Three-letter team code
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/club-stats/TOR/now"`

#### Get Club Stats by Season and Game Type
- **Endpoint**: `/v1/club-stats/{team}/{season}/{game-type}`
- **Method**: GET
- **Parameters**:
  - `team` (string) - Three-letter team code
  - `season` (int) - Season in YYYYYYYY format
  - `game-type` (int) - Game type (2 for regular season, 3 for playoffs)
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/club-stats/TOR/20232024/2"`

#### Get Team Roster As of Now
- **Endpoint**: `/v1/roster/{team}/current`
- **Method**: GET
- **Parameters**:
  - `team` (string) - Three-letter team code
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/roster/TOR/current"`

#### Get Team Roster by Season
- **Endpoint**: `/v1/roster/{team}/{season}`
- **Method**: GET
- **Parameters**:
  - `team` (string) - Three-letter team code
  - `season` (int) - Season in YYYYYYYY format
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/roster/TOR/20232024"`

### Schedule

#### Get Current Schedule
- **Endpoint**: `/v1/schedule/now`
- **Method**: GET
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/schedule/now"`

#### Get Schedule by Date
- **Endpoint**: `/v1/schedule/{date}`
- **Method**: GET
- **Parameters**:
  - `date` (string) - Date in YYYY-MM-DD format
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/schedule/2023-11-10"`

### Game Information

#### Get Daily Scores As of Now
- **Endpoint**: `/v1/score/now`
- **Method**: GET
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/score/now"`

#### Get Daily Scores by Date
- **Endpoint**: `/v1/score/{date}`
- **Method**: GET
- **Parameters**:
  - `date` (string) - Date in YYYY-MM-DD format
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/score/2023-11-10"`

#### Get Scoreboard
- **Endpoint**: `/v1/scoreboard/now`
- **Method**: GET
- **Example**: `curl -L -X GET "https://api-web.nhle.com/v1/scoreboard/now"`

#### Get Play By Play
- **Endpoint**: `/v1/gamecenter/{game-id}/play-by-play`
- **Method**: GET
- **Parameters**:
  - `game-id` (int) - Game ID
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/gamecenter/2023020204/play-by-play"`

#### Get Landing
- **Endpoint**: `/v1/gamecenter/{game-id}/landing`
- **Method**: GET
- **Parameters**:
  - `game-id` (int) - Game ID
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/gamecenter/2023020204/landing"`

#### Get Boxscore
- **Endpoint**: `/v1/gamecenter/{game-id}/boxscore`
- **Method**: GET
- **Parameters**:
  - `game-id` (int) - Game ID
- **Example**: `curl -X GET "https://api-web.nhle.com/v1/gamecenter/2023020204/boxscore"`

---

## NHL Stats API

Base URL: `https://api.nhle.com/stats/rest`

### Players

#### Get Player Information
- **Endpoint**: `/{lang}/players`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Query Parameters**:
  - `include` (string) - Optional
  - `exclude` (string) - Optional
  - `cayenneExp` (string) - Optional
  - `sort` (string) - Optional
  - `dir` (string) - Optional
  - `start` (int) - Optional
  - `limit` (int) - Optional (Note: a limit of -1 will return all results)
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/players?limit=3&sort=lastName&dir=asc&cayenneExp=currentTeamId=7"`

### Skaters

#### Get Skater Leaders
- **Endpoint**: `/{lang}/leaders/skaters/{attribute}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `attribute` (string) - Skater attribute
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/leaders/skaters/points"`

#### Get Skater Stats
- **Endpoint**: `/{lang}/skater/{report}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `report` (string) - Skater report
- **Query Parameters**:
  - `cayenneExp` (string) - Required
  - `isAggregate` (boolean) - Optional
  - `isGame` (boolean) - Optional
  - `factCayenneExp` (string) - Optional
  - `include` (string) - Optional
  - `exclude` (string) - Optional
  - `sort` (string) - Optional
  - `dir` (string) - Optional
  - `start` (int) - Optional
  - `limit` (int) - Optional
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/skater/summary?limit=72&start=17&sort=points&cayenneExp=seasonId=20232024"`

### Goalies

#### Get Goalie Leaders
- **Endpoint**: `/{lang}/leaders/goalies/{attribute}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `attribute` (string) - Goalie attribute
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/leaders/goalies/gaa"`

#### Get Goalie Stats
- **Endpoint**: `/{lang}/goalie/{report}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `report` (string) - Goalie report
- **Query Parameters**:
  - `cayenneExp` (string) - Required
  - Similar to skater stats query parameters
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/goalie/summary?limit=72&start=15&sort=wins&cayenneExp=seasonId=20232024"`

### Teams

#### Get Team Information
- **Endpoint**: `/{lang}/team`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/team"`

#### Get Team By ID
- **Endpoint**: `/{lang}/team/id/{id}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `id` (string) - Team ID
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/team/id/10"`

#### Get Team Stats
- **Endpoint**: `/{lang}/team/{report}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `report` (string) - Team report
- **Query Parameters**:
  - Similar to skater/goalie stats query parameters
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/team/summary?sort=shotsForPerGame&cayenneExp=seasonId=20232024%20and%20gameTypeId=2"`

### Season

#### Get Season
- **Endpoint**: `/{lang}/season`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/season"`

### Game

#### Get Game Information
- **Endpoint**: `/{lang}/game`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/game"`

#### Get Game Metadata
- **Endpoint**: `/{lang}/game/meta`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/game/meta"`

### Miscellaneous

#### Get Configuration
- **Endpoint**: `/{lang}/config`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/config"`

#### Ping the Server
- **Endpoint**: `/ping`
- **Method**: GET
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/ping"`

#### Get Shift Charts
- **Endpoint**: `/{lang}/shiftcharts?cayenneExp=gameId={game_id}`
- **Method**: GET
- **Parameters**:
  - `lang` (string) - Language code
  - `game_id` (int) - Game ID
- **Example**: `curl -X GET "https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=2021020001"`

---

## Notes

- Game types: `2` = Regular Season, `3` = Playoffs
- Season format: `YYYYYYYY` (e.g., `20232024` for 2023-2024 season)
- Date format: `YYYY-MM-DD` (e.g., `2023-11-10`)
- Team codes: Three-letter abbreviations (e.g., `TOR`, `BOS`, `NYR`)
- Player IDs: Numeric identifiers (e.g., `8478402`)
- Game IDs: Numeric identifiers (e.g., `2023020204`)

For more detailed information about NHL Edge Data endpoints and additional endpoints, refer to the full documentation.

