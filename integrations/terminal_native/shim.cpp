// Narrow C ABI: use the maintained native widget without a second Qt/PySide ABI.
#include <qtermwidget.h>
#include <QApplication>
#include <QBuffer>
#include <QFont>
#include <QKeyEvent>
#include <QThread>
#include <cstring>

static QTermWidget *terminal(void *pointer) {
    if (!qApp || QThread::currentThread() != qApp->thread())
        return nullptr;
    return static_cast<QTermWidget *>(pointer);
}

// A CAD host has single-key shortcuts. Claim only this renderer's key events
// before application shortcut filters consume ordinary terminal characters.
class TerminalKeyboardFilter final : public QObject {
public:
    explicit TerminalKeyboardFilter(QTermWidget *widget)
        : QObject(widget), widget_(widget) {
        qApp->installEventFilter(this);
    }
protected:
    bool eventFilter(QObject *target, QEvent *event) override {
        if (event->type() != QEvent::ShortcutOverride &&
            event->type() != QEvent::KeyPress)
            return false;
        if (target != widget_ && target != widget_->focusProxy())
            return false;
        if (event->type() == QEvent::ShortcutOverride) {
            event->accept();
            return true;
        }
        if (event->type() == QEvent::KeyPress) {
            widget_->sendKeyEvent(static_cast<QKeyEvent *>(event));
            event->accept();
            return true;
        }
        return false;
    }
private:
    QTermWidget *widget_;
};

extern "C" {
void *awb_terminal_create(void *parent, const char *resources) {
    if (!qApp || QThread::currentThread() != qApp->thread())
        return nullptr;
    auto *widget = new QTermWidget(0, static_cast<QWidget *>(parent));
    new TerminalKeyboardFilter(widget);
    const auto directory = QString::fromUtf8(resources);
    widget->addCustomColorSchemeDir(directory + QStringLiteral("/color-schemes"));
    widget->setCustomKeyBindingsDir(directory + QStringLiteral("/kb-layouts"));
    widget->setHistorySize(2000);
    widget->setScrollBarPosition(QTermWidgetInterface::ScrollBarRight);
    widget->setAutoClose(false);
    widget->setTerminalSizeHint(false);
    widget->setTerminalFont(QFont(QStringLiteral("Menlo"), 11));
    widget->setColorScheme(QStringLiteral("BreezeModified"));
    widget->setKeyBindings(QStringLiteral("macbook"));
    return widget;
}

int awb_terminal_start(void *pointer, const char *directory, const char *shell,
                       const char *const *arguments, int count) {
    auto *widget = terminal(pointer);
    if (!widget || count < 0 || count > 32)
        return -1;
    QStringList args;
    for (int index = 0; index < count; ++index)
        args.append(QString::fromUtf8(arguments[index]));
    widget->setWorkingDirectory(QString::fromUtf8(directory));
    widget->setShellProgram(QString::fromUtf8(shell));
    widget->setArgs(args);
    widget->startShellProgram();
    return widget->getShellPID();
}

void awb_terminal_environment(void *pointer, const char *const *entries, int count) {
    auto *widget = terminal(pointer);
    if (!widget || count < 0 || count > 64)
        return;
    QStringList environment;
    for (int index = 0; index < count; ++index)
        environment.append(QString::fromUtf8(entries[index]));
    widget->setEnvironment(environment);
}

void awb_terminal_send(void *pointer, const char *text, int length) {
    if (auto *widget = terminal(pointer))
        widget->sendText(QString::fromUtf8(text, length));
}

int awb_terminal_pid(void *pointer) {
    auto *widget = terminal(pointer);
    return widget ? widget->getShellPID() : -1;
}

int awb_terminal_foreground(void *pointer) {
    auto *widget = terminal(pointer);
    return widget ? widget->getForegroundProcessId() : -1;
}

int awb_terminal_columns(void *pointer) {
    auto *widget = terminal(pointer);
    return widget ? widget->screenColumnsCount() : -1;
}

int awb_terminal_rows(void *pointer) {
    auto *widget = terminal(pointer);
    return widget ? widget->screenLinesCount() : -1;
}

int awb_terminal_history_lines(void *pointer) {
    auto *widget = terminal(pointer);
    return widget ? widget->historyLinesCount() : -1;
}

int awb_terminal_history(void *pointer, char *destination, int capacity) {
    auto *widget = terminal(pointer);
    if (!widget || capacity < 1)
        return -1;
    QByteArray data;
    QBuffer buffer(&data);
    buffer.open(QIODevice::WriteOnly);
    widget->saveHistory(&buffer);
    const auto length = qMin(capacity - 1, static_cast<int>(data.size()));
    memcpy(destination, data.constData(), length);
    destination[length] = '\0';
    return length;
}

void awb_terminal_destroy(void *pointer) {
    if (auto *widget = terminal(pointer))
        delete widget;
}
}
