const fs = require("fs");
const {
  Document,
  Packer,
  Paragraph,
  TextRun,
  AlignmentType,
  HeadingLevel,
  BorderStyle,
  ExternalHyperlink,
  Footer,
  PageNumber,
} = require("docx");

const configPath = process.argv[2] || "./resume.config.infosys.js";
const config = require(configPath);

// ─── Helpers ──────────────────────────────────────────────────────────────────

function heading(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 240, after: 80 },
    border: {
      bottom: { style: BorderStyle.SINGLE, size: 6, color: "2E2E2E" },
    },
    children: [
      new TextRun({
        text,
        bold: true,
        size: 22,
        font: "Arial",
        color: "1A1A1A",
      }),
    ],
  });
}

function bodyText(text, opts = {}) {
  return new Paragraph({
    spacing: { after: 60 },
    children: [
      new TextRun({
        text,
        size: 20,
        font: "Arial",
        color: "333333",
        ...opts,
      }),
    ],
  });
}

function bulletItem(text, bold = false) {
  return new Paragraph({
    spacing: { after: 40 },
    indent: { left: 360, hanging: 180 },
    children: [
      new TextRun({
        text: "\u2022  ",
        size: 20,
        font: "Arial",
        color: "333333",
      }),
      new TextRun({
        text,
        size: 20,
        font: "Arial",
        color: "333333",
        bold,
      }),
    ],
  });
}

function emptyLine() {
  return new Paragraph({ spacing: { after: 80 }, children: [] });
}

// ─── Build Sections ───────────────────────────────────────────────────────────

function buildHeader() {
  const { header } = config;
  const children = [];

  children.push(
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { after: 40 },
      children: [
        new TextRun({
          text: header.name,
          bold: true,
          size: 32,
          font: "Arial",
          color: "111111",
        }),
      ],
    })
  );

  children.push(
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { after: 60 },
      children: [
        new TextRun({
          text: header.title,
          size: 21,
          font: "Arial",
          color: "555555",
          italics: true,
        }),
      ],
    })
  );

  children.push(
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { after: 80 },
      children: [
        new TextRun({
          text: `${header.location}  |  `,
          size: 19,
          font: "Arial",
          color: "444444",
        }),
        new TextRun({
          text: `${header.phone}  |  `,
          size: 19,
          font: "Arial",
          color: "444444",
        }),
        new ExternalHyperlink({
          children: [
            new TextRun({
              text: header.email,
              size: 19,
              font: "Arial",
              color: "1155CC",
              style: "Hyperlink",
            }),
          ],
          link: `mailto:${header.email}`,
        }),
        new TextRun({
          text: "  |  ",
          size: 19,
          font: "Arial",
          color: "444444",
        }),
        new ExternalHyperlink({
          children: [
            new TextRun({
              text: header.github,
              size: 19,
              font: "Arial",
              color: "1155CC",
              style: "Hyperlink",
            }),
          ],
          link: header.githubLink,
        }),
        new TextRun({
          text: "  |  ",
          size: 19,
          font: "Arial",
          color: "444444",
        }),
        new ExternalHyperlink({
          children: [
            new TextRun({
              text: header.linkedin,
              size: 19,
              font: "Arial",
              color: "1155CC",
              style: "Hyperlink",
            }),
          ],
          link: header.linkedinLink,
        }),
      ],
    })
  );

  return children;
}

function buildSummary() {
  return [heading("PROFESSIONAL SUMMARY"), bodyText(config.summary)];
}

function buildSkills() {
  const children = [heading("TECHNICAL SKILLS")];

  for (const skill of config.skills) {
    children.push(
      new Paragraph({
        spacing: { after: 40 },
        indent: { left: 180 },
        children: [
          new TextRun({
            text: `${skill.category}: `,
            bold: true,
            size: 20,
            font: "Arial",
            color: "222222",
          }),
          new TextRun({
            text: skill.items,
            size: 20,
            font: "Arial",
            color: "333333",
          }),
        ],
      })
    );
  }

  return children;
}

function buildExperience() {
  const children = [heading("PROFESSIONAL EXPERIENCE")];

  for (const job of config.experience) {
    children.push(
      new Paragraph({
        spacing: { before: 160, after: 20 },
        children: [
          new TextRun({
            text: job.role,
            bold: true,
            size: 21,
            font: "Arial",
            color: "1A1A1A",
          }),
          new TextRun({
            text: `  |  ${job.company}  |  ${job.location}`,
            size: 20,
            font: "Arial",
            color: "444444",
          }),
        ],
      })
    );

    children.push(
      new Paragraph({
        spacing: { after: 60 },
        children: [
          new TextRun({
            text: job.dates,
            italics: true,
            size: 19,
            font: "Arial",
            color: "666666",
          }),
        ],
      })
    );

    for (const bullet of job.bullets) {
      children.push(bulletItem(bullet));
    }

    children.push(emptyLine());
  }

  return children;
}

function buildProjects() {
  const children = [heading("FLAGSHIP AI PROJECTS")];

  for (const proj of config.projects) {
    const nameChildren = [
      new TextRun({
        text: proj.name,
        bold: true,
        size: 21,
        font: "Arial",
        color: "1A1A1A",
      }),
    ];

    if (proj.org) {
      nameChildren.push(
        new TextRun({
          text: `  |  ${proj.org}`,
          size: 19,
          font: "Arial",
          color: "666666",
          italics: true,
        })
      );
    }

    children.push(
      new Paragraph({
        spacing: { before: 140, after: 40 },
        children: nameChildren,
      })
    );

    for (const bullet of proj.bullets) {
      children.push(bulletItem(bullet));
    }
  }

  return children;
}

function buildAdditionalProjects() {
  const children = [heading("ADDITIONAL AI / SOFTWARE PROJECTS")];

  for (const proj of config.additionalProjects) {
    children.push(bulletItem(proj));
  }

  return children;
}

function buildEducation() {
  const { education } = config;
  return [
    heading("EDUCATION"),
    new Paragraph({
      spacing: { after: 40 },
      children: [
        new TextRun({
          text: education.degree,
          bold: true,
          size: 21,
          font: "Arial",
          color: "1A1A1A",
        }),
      ],
    }),
    new Paragraph({
      spacing: { after: 40 },
      children: [
        new TextRun({
          text: `${education.school}  |  ${education.dates}`,
          size: 20,
          font: "Arial",
          color: "444444",
        }),
      ],
    }),
  ];
}

function buildPublications() {
  const children = [heading("PUBLICATIONS")];

  for (const pub of config.publications) {
    children.push(
      new Paragraph({
        spacing: { after: 60 },
        indent: { left: 180 },
        children: [
          new TextRun({
            text: pub.citation + " ",
            size: 20,
            font: "Arial",
            color: "333333",
          }),
          new ExternalHyperlink({
            children: [
              new TextRun({
                text: `DOI: ${pub.doi}`,
                size: 19,
                font: "Arial",
                color: "1155CC",
                style: "Hyperlink",
              }),
            ],
            link: pub.doiLink,
          }),
        ],
      })
    );
  }

  return children;
}

function buildAchievements() {
  const children = [heading("LEADERSHIP & ACHIEVEMENTS")];

  for (const item of config.achievements) {
    children.push(bulletItem(item));
  }

  return children;
}

// ─── Assemble Document ────────────────────────────────────────────────────────

async function main() {
  const doc = new Document({
    creator: "Resume Generator",
    title: `${config.header.name} - Infosys Gen AI Engineer Resume`,
    description: "Tailored resume for Infosys Topaz Gen AI Engineer role",
    sections: [
      {
        properties: {
          page: {
            margin: {
              top: 720,
              right: 900,
              bottom: 720,
              left: 900,
            },
          },
        },
        footers: {
          default: new Footer({
            children: [
              new Paragraph({
                alignment: AlignmentType.CENTER,
                children: [
                  new TextRun({
                    text: "Page ",
                    size: 16,
                    font: "Arial",
                    color: "999999",
                  }),
                  new TextRun({
                    children: [PageNumber.CURRENT],
                    size: 16,
                    font: "Arial",
                    color: "999999",
                  }),
                  new TextRun({
                    text: " of ",
                    size: 16,
                    font: "Arial",
                    color: "999999",
                  }),
                  new TextRun({
                    children: [PageNumber.TOTAL_PAGES],
                    size: 16,
                    font: "Arial",
                    color: "999999",
                  }),
                ],
              }),
            ],
          }),
        },
        children: [
          ...buildHeader(),
          ...buildSummary(),
          ...buildSkills(),
          ...buildExperience(),
          ...buildProjects(),
          ...buildAdditionalProjects(),
          ...buildEducation(),
          ...buildPublications(),
          ...buildAchievements(),
        ],
      },
    ],
  });

  const buffer = await Packer.toBuffer(doc);
  const outPath = "MD_MAHMUDUN_NOBI_Infosys_GenAI_Engineer_Resume.docx";
  fs.writeFileSync(outPath, buffer);
  console.log(`Resume generated: ${outPath}`);
}

main().catch((err) => {
  console.error("Error generating resume:", err);
  process.exit(1);
});
