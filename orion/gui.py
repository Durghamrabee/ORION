"""Local ORION desktop interface; Tk updates occur only on the UI thread."""
import queue
import secrets
import threading
from . import __version__
from .cognition import CognitiveEngine, describe
from .interaction import Interaction
from .doctor import report

BG="#080f19"
PANEL="#101e2c"
ACCENT="#67e8f9"
FG="#e2e8f0"
MUTED="#9aafbf"


class Controller:
    """Headless UI contract: exact-plan approval, no implicit voice execution."""
    def __init__(self,core,planner=None):
        self.engine=CognitiveEngine(core,planner)

    def prepare(self,text):
        return self.engine.prepare(text.strip())

    def execute(self,plan,confirmed=False):
        if plan.requires_approval:
            return self.engine.execute(plan,approval=plan.fingerprint if confirmed is True else None,
                                       request_id=secrets.token_urlsafe(24) if confirmed is True else None)
        return self.engine.execute(plan)

    def simulate(self,plan):
        return self.engine.simulate(plan)


class Window:
    def __init__(self,root,core,planner=None,interaction=None):
        import tkinter as tk
        from tkinter import ttk, messagebox
        self.tk=tk
        self.messagebox=messagebox
        self.root=root
        self.core=core
        self.controller=Controller(core,planner)
        self.interaction=interaction or Interaction(core)
        self.results=queue.Queue()
        self.busy=False
        self.pending=None
        self.screen=None
        self.preview_window=None
        self.last_response=""
        self.buttons=[]
        root.title("ORION / Ω — Personal Assistant")
        root.geometry("1100x720")
        root.minsize(820,570)
        root.configure(bg=BG)
        style=ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton",background=PANEL,foreground=FG,padding=8)
        style.map("TButton",background=[("active","#254054"),("disabled","#16202a")])
        header=tk.Frame(root,bg=BG,padx=20,pady=12)
        header.pack(fill="x")
        tk.Label(header,text="Ω  O R I O N",font=("Segoe UI",24,"bold"),fg=ACCENT,bg=BG).pack(side="left")
        self.status=tk.StringVar(value="READY  ·  LOCAL INTERFACE")
        tk.Label(header,textvariable=self.status,fg=ACCENT,bg=BG,font=("Segoe UI",10)).pack(side="right")
        body=tk.Frame(root,bg=BG,padx=15,pady=8)
        body.pack(fill="both",expand=True)
        side=tk.Frame(body,bg=PANEL,width=230,padx=12,pady=12)
        side.pack(side="left",fill="y",padx=(0,12))
        side.pack_propagate(False)
        self.orb=tk.Canvas(side,width=200,height=180,bg=PANEL,highlightthickness=0)
        self.orb.pack()
        for radius in (35,48,63,78):
            self.orb.create_oval(100-radius,88-radius,100+radius,88+radius,outline=ACCENT,
                                 width=1,dash=(5,4) if radius!=48 else ())
        self.orb.create_text(100,88,text="Ω",font=("Segoe UI",34),fill=ACCENT)
        tk.Label(side,text=f"CORE  v{__version__}",fg=MUTED,bg=PANEL).pack(pady=(0,8))
        self.metric=tk.StringVar(value="System metrics: opt-in")
        tk.Label(side,textvariable=self.metric,fg=FG,bg=PANEL,justify="left",wraplength=205).pack(fill="x",pady=6)
        self.button(side,"System metrics",lambda:self.run(lambda:core.execute("system-metrics"),self.show_metrics),
                    enabled=core.allowed("system-metrics"))
        self.button(side,"Tasks",lambda:self.request("show tasks"))
        self.button(side,"Daily briefing",lambda:self.request("ملخص اليوم"))
        self.button(side,"Memory search",self.search_memory,enabled=core.allowed("search"))
        self.button(side,"Readiness check",self.readiness,enabled=self.interaction.readiness_allowed())
        self.button(side,"Open Notepad",lambda:self.launch("notepad"),enabled=self.interaction.allowed("desktop","write"))
        self.button(side,"Open Calculator",lambda:self.launch("calculator"),enabled=self.interaction.allowed("desktop","write"))
        main=tk.Frame(body,bg=PANEL,padx=16,pady=12)
        main.pack(side="left",fill="both",expand=True)
        tk.Label(main,text="COMMAND CENTER  /  AR · EN",fg=ACCENT,bg=PANEL,font=("Segoe UI",12,"bold")).pack(anchor="w")
        self.log=tk.Text(main,bg=BG,fg=FG,insertbackground=FG,wrap="word",font=("Segoe UI",12),
                         height=12,relief="flat",padx=10,pady=10,state="disabled")
        self.log.pack(fill="both",expand=True,pady=10)
        self.input=tk.StringVar()
        entry=tk.Entry(main,textvariable=self.input,bg=BG,fg=FG,insertbackground=FG,font=("Segoe UI",13),relief="flat")
        entry.pack(fill="x",ipady=9)
        entry.bind("<Return>",lambda event:self.request())
        entry.focus_set()
        bar=tk.Frame(main,bg=PANEL)
        bar.pack(fill="x",pady=8)
        self.button(bar,"Send",self.request,side="left")
        self.button(bar,"Mic · 5s",self.listen,side="left",enabled=self.interaction.allowed("voice"))
        self.button(bar,"Voice model",self.choose_model,side="left",enabled=self.interaction.allowed("voice"))
        self.button(bar,"Speak",self.speak,side="left",enabled=self.interaction.allowed("voice"))
        self.button(bar,"Screen",self.capture,side="left",enabled=self.interaction.allowed("vision"))
        self.button(bar,"Clear",self.clear,side="left")
        actions=tk.Frame(main,bg=PANEL)
        actions.pack(fill="x")
        self.approve_button=self.button(actions,"Approve exact plan",self.approve,side="left",enabled=False)
        self.simulate_button=self.button(actions,"Simulate",self.simulate,side="left",enabled=False)
        self.cancel_button=self.button(actions,"Cancel plan",self.cancel,side="left",enabled=False)
        self.append("ORION","Ready. Try: شنو مهامي | add task Review | ملخص اليوم")
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(60,self.poll)

    def button(self,parent,text,action,side=None,enabled=True):
        from tkinter import ttk
        b=ttk.Button(parent,text=text,command=action)
        b.pack(side=side or "top",fill="x" if side is None else "none",pady=3,padx=3)
        self.buttons.append((b,enabled))
        if not enabled:
            b.state(["disabled"])
        return b

    def refresh(self):
        for b,enabled in self.buttons:
            if b in (self.approve_button,self.simulate_button,self.cancel_button):
                enabled=self.pending is not None
            b.state(["!disabled"] if enabled and not self.busy else ["disabled"])

    def append(self,who,text):
        self.log.configure(state="normal")
        self.log.insert("end",who+"\n"+text[:32768]+"\n\n")
        # Bound in-memory visible transcript; no transcript file.
        if int(self.log.index("end-1c").split(".")[0])>800:
            self.log.delete("1.0","201.0")
        count=int(self.log.count("1.0","end-1c","chars")[0]) if self.log.compare("end-1c",">","1.0") else 0
        if count>131072:
            self.log.delete("1.0",f"1.0+{count-98304}c")
        self.log.see("end")
        self.log.configure(state="disabled")

    def run(self,work,done):
        if self.busy:
            return
        self.busy=True
        self.status.set("PROCESSING")
        self.refresh()
        def worker():
            try:
                self.results.put((done,work(),None))
            except Exception as exc:
                from .interaction import InteractionError
                self.results.put((done,None,str(exc) if isinstance(exc,InteractionError) else "Operation unavailable on this device."))
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        try:
            done,value,error=self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy=False
            self.status.set("AWAITING APPROVAL" if self.pending is not None else "READY")
            if error:
                self.append("ORION",error)
            else:
                done(value)
            self.refresh()
        self.root.after(60,self.poll)

    def request(self,text=None):
        if self.busy:
            return
        if self.pending is not None:
            self.append("ORION","Approve or cancel the pending plan first.")
            return
        value=(self.input.get() if text is None else text).strip()
        if not value:
            return
        self.input.set("")
        self.append("YOU",value)
        self.run(lambda:self.controller.prepare(value),self.prepared)

    def prepared(self,outcome):
        if not outcome.ok:
            self.show_outcome(outcome)
        elif outcome.plan.requires_approval:
            self.pending=outcome.plan
            self.append("PLAN — review before execution",describe(self.pending))
            self.status.set("AWAITING APPROVAL")
        else:
            self.run(lambda:self.controller.execute(outcome.plan),self.show_outcome)

    def show_outcome(self,outcome):
        self.last_response=outcome.text
        self.append("ORION · "+outcome.code,outcome.text)

    def approve(self):
        if self.busy or self.pending is None:
            return
        plan=self.pending
        if self.messagebox.askyesno("Approve plan",describe(plan)+"\n\nExecute these exact steps?"):
            self.pending=None
            self.run(lambda:self.controller.execute(plan,True),self.show_outcome)

    def simulate(self):
        if not self.busy and self.pending is not None:
            plan=self.pending
            self.run(lambda:self.controller.simulate(plan),self.show_outcome)

    def cancel(self):
        self.pending=None
        self.status.set("READY")
        self.append("ORION","Plan cancelled; nothing executed.")
        self.refresh()

    def show_metrics(self,result):
        self.metric.set(result.text if result.ok else result.code)
        self.append("SYSTEM",result.text)

    def readiness(self):
        if not self.interaction.readiness_allowed():
            self.append("ORION","Readiness inspection denied.")
            return
        self.run(lambda:report(self.interaction.speech_model),
                 lambda value:self.append("READINESS","\n".join(
                     f"{name}: {'available' if ok else 'missing / not configured'}"
                     for name,ok in value["checks"].items())+
                     "\nNative device tests still required."))

    def search_memory(self):
        from tkinter import simpledialog
        query=simpledialog.askstring("Memory search","Search notes for:",parent=self.root)
        if query and query.strip():
            self.request("search for "+query.strip())

    def choose_model(self):
        from tkinter import filedialog
        folder=filedialog.askdirectory(title="Select extracted local Vosk model",parent=self.root)
        if folder:
            try:
                self.interaction.select_model(folder)
            except ValueError as exc:
                self.messagebox.showerror("Voice model",str(exc))
            else:
                self.append("VOICE","Local model folder selected. Try Mic.")

    def launch(self,name):
        if self.messagebox.askyesno("Desktop action","Open Windows "+name+"?"):
            self.run(lambda:self.interaction.launch(name,confirmed=True),lambda text:self.append("DESKTOP",text))

    def listen(self):
        if self.messagebox.askyesno("Microphone","Record locally for 5 seconds? Audio is not saved or uploaded."):
            self.run(self.interaction.listen,self.input.set)

    def speak(self):
        if self.last_response and self.messagebox.askyesno("Speak response","Read the last response aloud using a local system voice?"):
            value=self.last_response[:1500]
            self.run(lambda:self.interaction.speak(value),lambda text:self.status.set(text))

    def capture(self):
        if self.screen is not None:
            self.messagebox.showinfo("ORION","Close the previous screen preview first.")
            return
        if self.messagebox.askyesno("Screen capture","Capture the primary display once for local preview?"):
            def work():
                image=self.interaction.capture()
                try:
                    summary=self.interaction.analyze(image)
                except Exception:
                    image.close()
                    raise
                return image,summary
            self.run(work,self.show_screen)

    def show_screen(self,value):
        from PIL import ImageTk
        if self.screen is not None:
            self.screen.close()
        self.screen,summary=value
        top=self.tk.Toplevel(self.root)
        self.preview_window=top
        top.title("ORION · Local screen preview")
        top.configure(bg=BG)
        preview=self.screen.copy()
        preview.thumbnail((900,550))
        photo=ImageTk.PhotoImage(preview,master=top)
        preview.close()
        label=self.tk.Label(top,image=photo,bg=BG)
        label.image=photo
        label.pack()
        self.tk.Label(top,text=summary,fg=FG,bg=BG,justify="left").pack(padx=10,pady=6)
        from tkinter import ttk
        language=self.tk.StringVar(value="eng")
        ttk.Combobox(top,textvariable=language,values=("eng","ara","eng+ara"),state="readonly").pack()
        def ocr():
            if self.busy or self.screen is None:
                return
            image=self.screen.copy()
            lang=language.get()
            def work():
                try:
                    return self.interaction.ocr(image,lang)
                finally:
                    image.close()
            self.run(work,lambda text:self.append("LOCAL OCR",text))
        ttk.Button(top,text="Extract text locally",command=ocr).pack(pady=5)
        def close_preview():
            if self.screen is not None:
                self.screen.close()
                self.screen=None
            self.preview_window=None
            top.destroy()
        top.protocol("WM_DELETE_WINDOW",close_preview)

    def clear(self):
        if self.busy:
            return
        self.pending=None
        self.last_response=""
        if self.screen is not None:
            self.screen.close()
            self.screen=None
        if self.preview_window is not None:
            self.preview_window.destroy()
            self.preview_window=None
        self.status.set("READY")
        self.log.configure(state="normal")
        self.log.delete("1.0","end")
        self.log.configure(state="disabled")
        self.refresh()

    def close(self):
        if self.busy:
            self.messagebox.showinfo("ORION","An operation is still running.")
            return
        if self.screen is not None:
            self.screen.close()
        self.root.destroy()


def run_gui(core,planner=None,interaction=None):
    try:
        import tkinter as tk
        root=tk.Tk()
    except (ImportError,RuntimeError):
        print("GUI unavailable: install Tk and use a graphical desktop.")
        return 1
    except Exception as exc:
        if exc.__class__.__name__!="TclError":
            raise
        print("GUI unavailable: graphical display not found.")
        return 1
    Window(root,core,planner,interaction)
    root.mainloop()
    return 0
