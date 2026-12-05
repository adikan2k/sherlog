"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

// Shows the message Sherlog's deliver step would post once a person approves. On this site
// nothing is sent: the button only reveals the saved text.
export function ApproveButton({ message }: { message: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex flex-col gap-4">
      <div>
        <Button
          size="lg"
          className="px-4"
          aria-expanded={open}
          aria-controls="approved-message"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? "Hide the message" : "Preview the approved report"}
        </Button>
      </div>
      {open && (
        <div id="approved-message" className="flex flex-col gap-3">
          <p className="font-mono text-xs tracking-wider text-primary uppercase">
            Simulated: nothing was sent
          </p>
          <p className="text-sm text-muted-foreground">
            This is the message the deliver step writes after a person approves. Here the
            button only shows it.
          </p>
          <pre className="max-h-[28rem] overflow-auto rounded-lg border border-border bg-card p-4 font-mono text-xs leading-relaxed whitespace-pre-wrap text-muted-foreground">
            {message}
          </pre>
        </div>
      )}
    </div>
  );
}
