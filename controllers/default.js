const Pty = require('node-pty');
const fs = require('fs');

// Safari can drop compressed WebSocket connections, so compression is off.
CONF.allow_websocket_compression = false;

exports.install = function () {

    ROUTE('/');
    WEBSOCKET('/', socket, ['raw']);

};

// Read a terminal size sent by the browser, kept within safe limits.
function terminalSize(value, fallback, max) {
    const size = Number.parseInt(value, 10);
    return size >= 10 && size <= max ? size : fallback;
}

function socket() {

    this.encodedecode = false;
    this.autodestroy();

    this.on('open', function (client) {

        // Spawn terminal
        client.tty = Pty.spawn('python3', ['run.py'], {
            name: 'xterm-color',
            cols: terminalSize(client.query.cols, 80, 500),
            rows: terminalSize(client.query.rows, 24, 200),
            cwd: process.env.PWD,
            env: process.env
        });

        client.tty.on('exit', function (code, signal) {
            client.tty = null;
            client.close();
            console.log("Process killed");
        });

        client.tty.on('data', function (data) {
            client.send(data);
        });

    });

    this.on('close', function (client) {
        if (client.tty) {
            client.tty.kill(9);
            client.tty = null;
            console.log("Process killed and terminal unloaded");
        }
    });

    this.on('message', function (client, msg) {
        client.tty && client.tty.write(msg);
    });
}

if (process.env.CREDS != null) {
    console.log("Creating creds.json file.");
    fs.writeFile('creds.json', process.env.CREDS, 'utf8', function (err) {
        if (err) {
            console.log('Error writing file: ', err);
        }
    });
}