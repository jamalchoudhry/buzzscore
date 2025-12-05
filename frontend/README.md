# BuzzScore UI

NHL game and player ratings app built with Next.js, TypeScript, and Tailwind CSS.

## Getting Started

Install dependencies:

```bash
npm install
```

Run the development server:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Project Structure

- `app/` - Next.js App Router pages
  - `page.tsx` - Home page with standings and game banner
  - `games/[gameId]/page.tsx` - Game detail page with player ratings
- `components/` - Reusable React components
  - `GameScoreBanner.tsx` - Game score display
  - `StandingsCard.tsx` - Division standings panel
  - `PlayerRatingGrid.tsx` - 3x6 grid of player ratings with black pucks
  - `RatingBadge.tsx` - Colored rating badge (red/green/blue)
- `types/` - TypeScript interfaces
- `data/` - Dummy data for development

## Features

- Home page with division standings, main game banner, and player summaries
- Game detail page with player rating grid (black circular pucks)
- Color-coded ratings: red (< 4.5), green (4.5-7.5), blue (> 7.5)
- Responsive design with Tailwind CSS
- Clean, neutral grey aesthetic

