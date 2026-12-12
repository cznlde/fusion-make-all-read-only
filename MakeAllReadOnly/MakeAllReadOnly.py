"""Autodesk Fusion Personal Use add-in."""
from collections import deque
from pathlib import Path
from threading import Timer
from time import monotonic
from uuid import uuid4

import adsk
import adsk.core


TITLE = 'Make All Read-Only'
COMMAND_ID = 'MakeAllReadOnly_11ed17f9'
EVENT_ID = COMMAND_ID + '_BatchTick'
PANEL_ID = COMMAND_ID + '_Utilities'
POLL_INTERVAL = 0.25
TIMEOUT = 15.0

_app = None
_ui = None
_definition = None
_control = None
_created_panel = None
_event = None
_handlers = []
_button_panels = []
_command_handlers = {}
_batch = None


def file_id(document):
    if document and document.isValid:
        data_file = document.dataFile
        if data_file:
            return data_file.id
    return None


def editable_files():
    limits = _app.data.personalUseLimits
    if not limits or not limits.isValid:
        raise RuntimeError('Deze functie vereist Fusion for Personal Use.')
    return {f.id: f for f in limits.editableFiles}


def idle():
    return _ui.activeCommand in ('', 'SelectCommand')


class Batch:
    def __init__(self):
        self.token = uuid4().hex
        self.timer = None
        self.original = None
        self.protected = set()
        self.pending = deque()
        self.current = None
        self.results = []
        self.deadline = monotonic() + TIMEOUT
        self.started = False

    def schedule(self):
        # The timer only posts an event. Document/UI API calls run on Fusion's main thread.
        def post(app, token):
            if not app.fireCustomEvent(EVENT_ID, token):
                print(TITLE + ': Fusion weigerde het batch-event.')

        self.timer = Timer(POLL_INTERVAL, post, (_app, self.token))
        self.timer.daemon = True
        self.timer.start()

    def tick(self):
        if not idle():
            if monotonic() < self.deadline:
                return
            self.finish('Fusion hield een ander commando actief.')
            return

        if not self.started:
            self.original = _app.activeDocument
            self.protected = {file_id(doc) for doc in _app.documents}
            self.pending = deque((key, f.name) for key, f in editable_files().items())
            self.started = True

        if self.current:
            self.verify()
        elif self.pending:
            self.process_next()
        else:
            self.finish()

    def process_next(self):
        key, name = self.pending.popleft()
        document = None
        opened_here = False
        dispatch_attempted = False
        try:
            fresh_file = editable_files().get(key)
            if fresh_file is None:
                self.results.append(('Overgeslagen', name, 'inmiddels uit de lijst Editable'))
                return

            existing = [doc for doc in _app.documents if file_id(doc) == key]
            if len(existing) > 1:
                self.results.append(('Overgeslagen', name, 'meerdere geopende versies'))
                return

            document = existing[0] if existing else _app.documents.open(fresh_file)
            opened_here = not existing and key not in self.protected
            if file_id(document) != key:
                raise RuntimeError('Fusion gaf geen document met de verwachte bestands-ID terug.')
            if document.isModified:
                detail = 'niet-opgeslagen wijzigingen, tabblad open'
                self.results.append(('Overgeslagen', name, detail))
                return

            # Activation can change workspaces. Recheck both the active file and its edits.
            document.activate()
            if file_id(_app.activeDocument) != key or not idle():
                raise RuntimeError('Het gewenste document kon niet veilig worden geactiveerd.')
            if document.isModified or _app.activeDocument.isModified:
                self.results.append(('Overgeslagen', name, 'niet-opgeslagen wijzigingen, tabblad open'))
                return

            self.current = (key, name, document, opened_here)
            self.deadline = monotonic() + TIMEOUT
            dispatch_attempted = True
            _app.executeTextCommand('Commands.Start ActiveDocumentDeactivateCommand')
            adsk.doEvents()
        except Exception as exc:
            detail = str(exc)
            if opened_here:
                detail += ' Het door de add-in geopende tabblad is niet gesloten.'
            self.results.append(('Fout', name, detail))
            self.current = None
            if dispatch_attempted:
                self.finish('Het resultaat van het interne Fusion-commando is onzeker.')

    def verify(self):
        key, name, document, opened_here = self.current
        # The data panel and the document can refresh on different event-loop turns.
        data_file = document.dataFile if file_id(document) == key else None
        if key in editable_files() or not data_file or not data_file.isReadOnly:
            if monotonic() >= self.deadline:
                self.finish('Fusion bevestigde de nieuwe bestandsstatus niet binnen 15 seconden.')
            return

        detail = 'bestaand tabblad behouden'
        if opened_here:
            if document.isModified:
                detail = 'tabblad open wegens niet-opgeslagen wijzigingen'
            else:
                try:
                    # Keep Fusion's save prompt available if it detects a late change.
                    detail = 'tabblad gesloten' if document.close(True) else 'sluiten geweigerd, tabblad open'
                except Exception as exc:
                    detail = f'sluiten mislukt ({exc})'
        self.results.append(('Read-Only', name, detail))
        self.current = None
        self.deadline = monotonic() + TIMEOUT

    def finish(self, reason=None):
        global _batch
        if self.current:
            _, name, _, _ = self.current
            self.results.append(('Onbevestigd', name, 'geen tabblad gesloten'))
            self.current = None
        for _, name in self.pending:
            self.results.append(('Niet verwerkt', name, 'batch afgebroken'))
        self.pending.clear()

        notes = []
        if reason:
            notes.append(reason)
        try:
            if not reason and self.original and self.original.isValid and idle():
                self.original.activate()
        except Exception as exc:
            notes.append(f'Oorspronkelijk actief tabblad herstellen: {exc}')
        try:
            notes.append(f'Nog Editable volgens Fusion: {len(editable_files())}.')
        except Exception:
            pass

        categories = ('Read-Only', 'Overgeslagen', 'Fout', 'Onbevestigd', 'Niet verwerkt')
        counts = {category: 0 for category in categories}
        for category, _, _ in self.results:
            counts[category] += 1
        lines = [' | '.join(f'{key}: {value}' for key, value in counts.items())]
        lines.extend(notes)
        lines.extend(f'{name} — {category} ({detail})' for category, name, detail in self.results)
        _batch = None
        _ui.messageBox('\n'.join(lines), TITLE)


class BatchTick(adsk.core.CustomEventHandler):
    def notify(self, args):
        batch = _batch
        if not batch or args.additionalInfo != batch.token or batch.timer is None:
            return
        batch.timer = None
        try:
            batch.tick()
            if _batch is batch:
                batch.schedule()
        except Exception as exc:
            if _batch is batch:
                batch.finish(f'Batch afgebroken: {exc}')


class CommandExecute(adsk.core.CommandEventHandler):
    def __init__(self, token):
        super().__init__()
        self.token = token

    def notify(self, args):
        _command_handlers[self.token][2] = True


class CommandDestroy(adsk.core.CommandEventHandler):
    def __init__(self, token):
        super().__init__()
        self.token = token

    def notify(self, args):
        global _batch
        handlers = _command_handlers.pop(self.token, None)
        if handlers and handlers[2] and _batch is None:
            # No document work in a Fusion command callback, including destroy.
            _batch = Batch()
            _batch.schedule()


class CommandCreated(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        token = uuid4().hex
        execute = CommandExecute(token)
        destroy = CommandDestroy(token)
        _command_handlers[token] = [execute, destroy, False]
        args.command.execute.add(execute)
        args.command.destroy.add(destroy)


def run(context):
    global _app, _ui, _definition, _control, _created_panel, _event
    if _definition:
        return

    _app = adsk.core.Application.get()
    _ui = _app.userInterface
    try:
        workspace = _ui.workspaces.itemById('FusionSolidEnvironment')
        tabs = workspace.toolbarTabs
        tab = tabs.itemById('ToolsTab') or tabs.itemById('UtilitiesTab')
        if not tab:
            tab = next((item for item in tabs if item.name.strip().casefold() == 'utilities'), None)
        panel = workspace.toolbarPanels.itemById('SolidScriptsAddinsPanel')
        if not panel and tab:
            _created_panel = tab.toolbarPanels.add(PANEL_ID, 'Utilities')
            panel = _created_panel
        if not panel:
            raise RuntimeError('Het Fusion-tabblad Utilities is niet gevonden.')

        _event = _app.registerCustomEvent(EVENT_ID)
        batch_tick = BatchTick()
        _handlers.append(batch_tick)
        if not _event.add(batch_tick):
            raise RuntimeError('Registratie van het batch-event mislukt.')

        _definition = _ui.commandDefinitions.addButtonDefinition(
            COMMAND_ID, TITLE, 'Maak alle ongewijzigde Editable-bestanden Read-Only.',
            str(Path(__file__).with_name('resources'))
        )
        created = CommandCreated()
        _handlers.append(created)
        if not _definition.commandCreated.add(created):
            raise RuntimeError('Registratie van de werkbalkactie mislukt.')
        _control = panel.controls.addCommand(_definition)
        if not _control:
            raise RuntimeError('De werkbalkknop kon niet worden toegevoegd.')
        _control.isPromotedByDefault = False
        _control.isPromoted = False
        if tab:
            panels = tab.toolbarPanels
            panel_id = COMMAND_ID + '_' + tab.id
            button_panel = panels.itemById(panel_id)
            if not button_panel:
                button_panel = panels.add(panel_id, 'Read-Only')
            _button_panels.append(button_panel)
            button = button_panel.controls.itemById(COMMAND_ID)
            if not button:
                button = button_panel.controls.addCommand(_definition)
            button.isPromotedByDefault = True
            button.isPromoted = True
    except Exception as exc:
        stop(context)
        _ui.messageBox(f'Laden mislukt: {exc}', TITLE)


def stop(context):
    global _batch, _control, _definition, _created_panel, _event
    batch, _batch = _batch, None
    if batch and batch.timer:
        batch.timer.cancel()

    for button_panel in _button_panels:
        if button_panel and button_panel.isValid:
            button_panel.deleteMe()
    _button_panels.clear()
    for item in (_control, _definition, _created_panel):
        try:
            if item and item.isValid:
                item.deleteMe()
        except Exception as exc:
            print(f'{TITLE}: opruimen mislukt: {exc}')
    _control = _definition = _created_panel = None
    if _event:
        try:
            _app.unregisterCustomEvent(EVENT_ID)
        except Exception as exc:
            print(f'{TITLE}: batch-event afmelden mislukt: {exc}')
        _event = None
    _handlers.clear()
    _command_handlers.clear()
