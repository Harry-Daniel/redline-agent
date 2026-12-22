// The safety wording has to stay true, so it is tested. Run with `bun run test`.
import { expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { DryRunLabel } from "./DryRunBadge";
import { PublishConfirm } from "./PublishButton";
import { NotPostedConfirm } from "./UnconfirmedNotice";

const noop = () => {};
const text = (node: React.ReactNode) =>
  renderToStaticMarkup(node).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

test("dry-run label covers the assistant only", () => {
  const label = text(<DryRunLabel dryRun />);
  expect(label).toContain("the assistant will not post for real");
  expect(label).toContain("Post to LinkedIn button still does");
  expect(label).not.toContain("nothing will be posted");
  expect(text(<DryRunLabel dryRun={false} />)).toContain("LIVE");
});

test("publishing asks for confirmation first", () => {
  const confirm = text(
    <PublishConfirm publishing={false} error={null} onConfirm={noop} onCancel={noop} />,
  );
  expect(confirm).toContain("This will post to LinkedIn for real.");
  expect(confirm).toContain("Cancel");
});

test("marking as not posted warns about posting twice", () => {
  const confirm = text(
    <NotPostedConfirm pending={false} onConfirm={noop} onCancel={noop} />,
  );
  expect(confirm).toContain("posting it twice");
  expect(confirm).toContain("Cancel");
});
