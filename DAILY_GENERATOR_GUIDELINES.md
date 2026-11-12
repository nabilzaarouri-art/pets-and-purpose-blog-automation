# Daily Pet Blog Generator - Delivery Specification

For every daily run of the Daily Pet Blog Generator on `petsandpurpose.net` (producing 2 blog posts as WordPress drafts), the generator output MUST explicitly present the following 6 metadata fields for each post:

```markdown
### [Species] Post
Focus Keyword:
Secondary Keywords:
SEO Title:
Meta Description:
URL Slug:
Featured Image Alt Text:
```

### Standards
1. **Focus Keyword**: Single primary phrase from verified Google Trends research, exact match.
2. **Secondary Keywords**: 3–5 high-intent co-occurring LSI/PAA keyword variations.
3. **SEO Title**: 50–60 characters, front-loading the primary keyword with numbers and power sentiment words.
4. **Meta Description**: 140–158 characters, front-loading the keyword/solution and ending with an actionable call-to-action (CTA).
5. **URL Slug**: Clean, lowercase, hyphenated URL matching the focus keyword.
6. **Featured Image Alt Text**: Natural, descriptive alt text containing the focus keyword without keyword stuffing.
