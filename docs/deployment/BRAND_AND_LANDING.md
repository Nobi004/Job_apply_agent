# CareerOS brand and landing page

## Plan and positioning

1. Position CareerOS as a free personal workspace for discovering remote jobs,
   reviewing resumes and preparing for the next career move.
2. Create a blue-purple progress symbol, paired with a readable CareerOS wordmark.
3. Publish a public landing page at `/`, with an illustrative product preview,
   three feature pillars, a getting-started guide, free plan details and FAQs.
4. Reuse the mark on authentication screens, the sidebar and browser icons.
5. Verify mobile/desktop rendering, links, FAQ disclosures, lint, types and build;
   commit and release through the existing Azure F1 pipeline.

## Design decisions

The landing page follows the existing deep navy, glass panels and blue-purple
accent palette. Authentication and workspace colors retain their original design. The headline
"Less searching. More moving forward." focuses on the user's progress. The
primary action opens Google-capable sign-in, or the workspace for an authenticated
user. The root stays public for both visitors and existing users.

The sample roles are explicitly illustrative. No testimonials, hiring statistics,
AI guarantees or paid capabilities are advertised. Free hosting/upload limits,
on-demand Remotive search and local resume rules are described in the page.

## Generated asset

File: `frontend/public/brand/careeros-mark.png`.
Method: built-in imagegen, transparent background. The original generated output
is preserved outside the repository; the production asset is copied into it.

Prompt: "Use case: logo-brand. Create a professional standalone symbol for
CareerOS, a free career planning and job discovery platform. A bold, compact
geometric C-shaped orbital path that turns into a small ascending arrow at its
upper right; suggests personal progress and a clear next step. Flat vector-like
solid vivid burnt orange #ef5b35. Strong balanced silhouette, precise rounded
corners, thick strokes, generous open negative space, excellent legibility at
32px. One single icon centered filling 80 percent of square canvas. Genuine
transparent background. No text, no letters beyond the abstract C shape, no
wordmark, no mockup, no shadows, no gradients, no 3D, no extra decorations."

The page uses scoped CSS to preserve the original dashboard styling. Native FAQ disclosures,
keyboard focus indicators, a skip link and reduced-motion styles are included.
No new services, package dependencies, billing or permissions are introduced.

The generated mark was subsequently edited with built-in imagegen to match the
original theme. Edit prompt: "Recolor this CareerOS logo to match an existing
dark navy glassmorphism interface with blue #667eea and purple #764ba2 accents.
Change only the orange fill to a smooth subtle blue-to-purple gradient. Preserve
the exact C-shaped path and upward arrow silhouette, proportions, position,
transparent background and rounded geometry. Remove any stray flecks outside
the solid symbol for a clean professional small-size logo. No added shapes,
no text, no shadows, no background."
