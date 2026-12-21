// The visual preview creates an email draft without submitting data to a third party.
window.adaptlinkPrepareContactDraft = async function prepareContactDraft(fields) {
  const singleLine = (field, maxLength) => String(fields.get(field) ?? "").replace(/[\r\n]+/g, " ").trim().slice(0, maxLength);
  const name = singleLine("name", 160);
  const replyTo = singleLine("email", 254);
  const subject = singleLine("subject", 240) || "联系 AdaptLink";
  const message = String(fields.get("message") ?? "").trim();

  if (!name || !/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(replyTo) || !message || message.length > 12000) {
    return Response.json({ errors: [{ message: "请检查姓名、邮箱和正文。" }] }, { status: 422 });
  }

  const subjectBytes = new TextEncoder().encode(subject);
  const encodedSubject = btoa(String.fromCharCode(...subjectBytes));
  const draft = [
    "X-Unsent: 1",
    `Reply-To: ${replyTo}`,
    `Subject: =?UTF-8?B?${encodedSubject}?=`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=UTF-8",
    "Content-Transfer-Encoding: 8bit",
    "",
    message.replace(/\r?\n/g, "\r\n"),
    "",
    name,
    replyTo,
  ].join("\r\n");

  const url = URL.createObjectURL(new Blob([draft], { type: "message/rfc822" }));
  const download = document.createElement("a");
  download.href = url;
  download.download = "AdaptLink-联系草稿.eml";
  document.body.append(download);
  download.click();
  download.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return Response.json({ draft: true });
};
