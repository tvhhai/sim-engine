import { Children, isValidElement, memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  ActionIcon,
  Alert,
  Anchor,
  Blockquote,
  Button,
  CopyButton,
  Loader,
  ScrollArea,
  Select,
  Table,
  Text,
  Tooltip,
  Typography,
  useComputedColorScheme,
} from "@mantine/core";
import { Check, Copy, FlaskConical, MonitorPlay } from "lucide-react";
import ReactMarkdown, { defaultUrlTransform } from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";
import { useStudio } from "../studio/StudioContext";
import { useRoute } from "../studio/router";
import {
  docAssetUrl,
  episodeIndex,
  headings,
  parseStudioLink,
  slugify,
} from "../studio/docs";
import { DocDiagram } from "../components/DocDiagram";
import { DocImage } from "../components/DocImage";

type DocInfo = { name: string; title: string; kind?: "md" | "html" };

function textOf(node: ReactNode): string {
  return Children.toArray(node)
    .map((child) =>
      typeof child === "string" || typeof child === "number"
        ? String(child)
        : isValidElement<{ children?: ReactNode }>(child)
          ? textOf(child.props.children)
          : "",
    )
    .join("");
}

export default function DocsScreen() {
  const { catalog, loadCase, setError } = useStudio();
  const route = useRoute();
  const dark = useComputedColorScheme("dark") === "dark";
  const [docs, setDocs] = useState<DocInfo[] | null>(null),
    [markdown, setMarkdown] = useState(""),
    [failure, setFailure] = useState("");
  const name = route.params.get("doc") || docs?.[0]?.name || "";
  // Báo cáo / sổ tay có bản HTML viết tay (docs/html): hiện nguyên trang đó, md chỉ là bản gốc cho agent
  const current = docs?.find((d) => d.name === name);
  const isReport = current?.kind === "html";

  useEffect(() => {
    fetch("/studio/docs")
      .then((r) => r.json())
      .then((d: { docs: DocInfo[] }) => setDocs(d.docs))
      .catch((e: Error) => setFailure(e.message));
  }, []);
  useEffect(() => {
    if (!name || !docs || isReport) return;
    setMarkdown("");
    fetch(`/studio/docs/${encodeURIComponent(name)}.md`)
      .then((r) => {
        if (!r.ok) throw new Error(`Không có hướng dẫn "${name}"`);
        return r.text();
      })
      .then(setMarkdown)
      .catch((e: Error) => setFailure(e.message));
  }, [name, docs, isReport]);
  // Mở link có #mục: cuộn tới đúng tiêu đề sau khi nội dung đã dựng xong
  const section = route.params.get("section");
  useEffect(() => {
    if (markdown && section)
      document.getElementById(section)?.scrollIntoView({ block: "start" });
  }, [markdown, section]);

  const toc = useMemo(() => headings(markdown), [markdown]);
  const [active, setActive] = useState("");
  // Đánh dấu mục đang đọc: tiêu đề cuối cùng đã cuộn qua mép trên (dưới thanh chọn dính), và giữ mục đó trong tầm nhìn của mục lục
  useEffect(() => {
    if (!toc.length) return;
    const scroller = document.querySelector(".studio-content") ?? window;
    let frame = 0;
    const update = () => {
      frame = 0;
      let current = toc[0].id;
      for (const h of toc) {
        const el = document.getElementById(h.id);
        if (el && el.getBoundingClientRect().top <= 140) current = h.id;
      }
      setActive(current);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    scroller.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      scroller.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [toc]);
  useEffect(() => {
    const link = document.querySelector<HTMLElement>(".docs-toc a.toc-active");
    const viewport = link?.closest<HTMLElement>(".mantine-ScrollArea-viewport");
    if (!link || !viewport) return;
    const top = link.offsetTop, bottom = top + link.offsetHeight;
    if (top < viewport.scrollTop) viewport.scrollTop = top - 8;
    else if (bottom > viewport.scrollTop + viewport.clientHeight) viewport.scrollTop = bottom - viewport.clientHeight + 8;
  }, [active]);

  async function openStudioLinkNow(href: string) {
    const link = parseStudioLink(href);
    if (!link) return;
    const index = episodeIndex(catalog, link.source, link.seed);
    if (index === null) {
      setError(
        `Seed ${link.seed} chưa có trong bộ replay. Chạy make_replay có seed này rồi mở lại.`,
      );
      return;
    }
    try {
      if (link.screen === "lab") await loadCase(link.source, index);
      else
        route.navigate("replay", {
          source: link.source,
          episode: index,
          step: link.step,
        });
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // Thân bài nhận callback ổn định: catalog đổi cũng không dựng lại Markdown
  const linkRef = useRef(openStudioLinkNow);
  linkRef.current = openStudioLinkNow;
  const openStudioLink = useCallback((href: string) => linkRef.current(href), []);
  const routeRef = useRef(route);
  routeRef.current = route;
  const navigateSection = useCallback(
    (section: string) => routeRef.current.navigate("docs", { doc: name, section }, true),
    [name],
  );

  return (
    <div className={`standard-screen docs-screen${isReport ? " docs-screen-report" : ""}`}>
      <div className="screen-toolbar">
        <div>
          <Text fw={600}>Hướng dẫn</Text>
          <Text size="sm" c="dimmed">
            {isReport
              ? `Báo cáo HTML: docs/html/${name}.html (bản gốc docs/${name}.md).`
              : "Đọc từ docs/*.md (cùng file trên GitHub). Nút xanh mở thẳng Replay hoặc Lab."}
          </Text>
        </div>
        {docs && docs.length > 1 && (
          <Select
            aria-label="Chọn hướng dẫn"
            data={[
              { group: "Hướng dẫn", items: docs.filter((d) => d.kind !== "html").map((d) => ({ value: d.name, label: d.title })) },
              { group: "Báo cáo / sổ tay", items: docs.filter((d) => d.kind === "html").map((d) => ({ value: d.name, label: d.title })) },
            ].filter((g) => g.items.length)}
            w={360}
            comboboxProps={{ width: 420 }}
            value={name}
            onChange={(v) => v && route.navigate("docs", { doc: v })}
            allowDeselect={false}
          />
        )}
      </div>
      {failure && (
        <Alert color="red" title="Không tải được hướng dẫn">
          {failure}
        </Alert>
      )}
      {isReport && (
        <iframe
          key={`${name}-${dark}`}
          className="docs-report"
          title={current?.title}
          src={`/studio/docs/html/${encodeURIComponent(name)}.html?theme=${dark ? "dark" : "light"}&embed=1`}
        />
      )}
      {!isReport && !markdown && !failure && <Loader />}
      {!isReport && markdown && (
        <div className="docs-layout">
          <nav className="docs-toc" aria-label="Mục lục">
            <ScrollArea.Autosize mah="calc(100vh - 180px)">
              {toc.map((h) => (
                <a
                  key={h.id}
                  href={`#/docs?doc=${name}&section=${h.id}`}
                  className={[h.depth === 3 ? "toc-sub" : "", h.id === active ? "toc-active" : ""].filter(Boolean).join(" ") || undefined}
                  aria-current={h.id === active ? "location" : undefined}
                  onClick={(e) => {
                    e.preventDefault();
                    route.navigate("docs", { doc: name, section: h.id }, true);
                    document.getElementById(h.id)?.scrollIntoView({ block: "start" });
                  }}
                >
                  {h.text}
                </a>
              ))}
            </ScrollArea.Autosize>
          </nav>
          <DocBody
            markdown={markdown}
            name={name}
            dark={dark}
            openStudioLink={openStudioLink}
            navigateSection={navigateSection}
          />
        </div>
      )}
    </div>
  );
}

// react-markdown bỏ các scheme lạ; giữ lại studio: để mở Replay / Lab
const urlTransform = (url: string) => (url.startsWith("studio:") ? url : defaultUrlTransform(url));
const remarkPlugins = [remarkGfm];
const rehypePlugins = [rehypeRaw];

const heading =
  (Tag: "h2" | "h3") =>
  ({ children }: { children?: ReactNode }) => (
    <Tag id={slugify(textOf(children))}>{children}</Tag>
  );

// Khối code có nút copy ở góc phải
function CodeBlock({ children }: { children?: ReactNode }) {
  const text = textOf(children).replace(/\n$/, "");
  return (
    <div className="doc-code">
      <pre>{children}</pre>
      <CopyButton value={text} timeout={1500}>
        {({ copied, copy }) => (
          <Tooltip label={copied ? "Đã copy" : "Copy"} withArrow position="left">
            <ActionIcon
              className="doc-code-copy"
              variant="default"
              size="sm"
              color={copied ? "teal" : "gray"}
              aria-label={copied ? "Đã copy" : "Copy code"}
              onClick={copy}
            >
              {copied ? <Check size={14} /> : <Copy size={14} />}
            </ActionIcon>
          </Tooltip>
        )}
      </CopyButton>
    </div>
  );
}

// Thân bài Markdown. memo + components ổn định: cuộn trang (đổi mục đang đọc ở mục lục) không làm React
// gỡ rồi dựng lại sơ đồ Mermaid / ảnh, nguyên nhân chart bị giật khi cuộn trước đây.
const DocBody = memo(function DocBody({
  markdown,
  name,
  dark,
  openStudioLink,
  navigateSection,
}: {
  markdown: string;
  name: string;
  dark: boolean;
  openStudioLink: (href: string) => void;
  navigateSection: (section: string) => void;
}) {
  const components = useMemo<Components>(
    () => ({
      h2: heading("h2"),
      h3: heading("h3"),
      a: ({ href, children }) => {
        const link = parseStudioLink(href);
        if (link)
          return (
            <Button
              component="span"
              role="link"
              tabIndex={0}
              size="compact-sm"
              variant="light"
              leftSection={
                link.screen === "lab" ? <FlaskConical size={14} /> : <MonitorPlay size={14} />
              }
              onClick={() => openStudioLink(href!)}
              onKeyDown={(e) => e.key === "Enter" && openStudioLink(href!)}
            >
              {children}
            </Button>
          );
        if (href?.startsWith("#"))
          return (
            <Anchor
              href={`#/docs?doc=${name}&section=${href.slice(1)}`}
              onClick={(e) => {
                e.preventDefault();
                navigateSection(href.slice(1));
              }}
            >
              {children}
            </Anchor>
          );
        return (
          <Anchor href={href} target="_blank" rel="noreferrer">
            {children}
          </Anchor>
        );
      },
      img: ({ src, alt }) => <DocImage src={docAssetUrl(src as string)} alt={alt} />,
      table: ({ children }) => (
        <Table.ScrollContainer minWidth={480}>
          <Table withTableBorder withColumnBorders striped>
            {children}
          </Table>
        </Table.ScrollContainer>
      ),
      blockquote: ({ children }) => (
        <Blockquote color="teal" className="doc-note">
          {children}
        </Blockquote>
      ),
      code: ({ className, children }) => {
        const lang = /language-(\w+)/.exec(className || "")?.[1];
        if (lang === "mermaid") return <DocDiagram code={textOf(children).trim()} dark={dark} />;
        return <code className={className}>{children}</code>;
      },
      pre: ({ children }) => {
        // Sơ đồ mermaid không nằm trong khung <pre> và không có nút copy
        const only = Children.toArray(children)[0];
        if (
          isValidElement<{ className?: string }>(only) &&
          /language-mermaid/.test(only.props.className || "")
        )
          return <>{children}</>;
        return <CodeBlock>{children}</CodeBlock>;
      },
    }),
    [name, dark, openStudioLink, navigateSection],
  );
  return (
    <Typography className="docs-body">
      <ReactMarkdown
        remarkPlugins={remarkPlugins}
        rehypePlugins={rehypePlugins}
        components={components}
        urlTransform={urlTransform}
      >
        {markdown}
      </ReactMarkdown>
    </Typography>
  );
});
