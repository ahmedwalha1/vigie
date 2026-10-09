/** Fetch a file and hand it to the browser as a download (reports failures instead of failing silently). */
export async function download(url: string, fallbackName: string): Promise<void> {
  const res = await fetch(url)
  if (!res.ok) {
    let msg = res.statusText
    try {
      msg = (await res.json())?.error?.message ?? msg
    } catch {
      /* keep statusText */
    }
    throw new Error(msg)
  }
  const cd = res.headers.get('Content-Disposition') ?? ''
  const name = /filename="?([^";]+)"?/.exec(cd)?.[1] ?? fallbackName
  const blob = await res.blob()
  const href = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = href
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(href), 10_000)
}
