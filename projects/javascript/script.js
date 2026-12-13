class Game {
    constructor(canvas , context) {
        this.canvas = canvas;
        this.context = context;
        this.width = this.canvas.width;
        this.height = this.canvas.height;
        this.player = new Player(this);
    }

    render(){
        this.player.draw();
        this.player.update();
    }
}

window.addEventListener('load',function(){
    const canvas = document.getElementById('Screen');
    const context = canvas.getContext('2d');
    canvas.width = 720;
    canvas.height = 720;

    const game = new Game(canvas , context);
    function animate(){
        context.clearRect(0,0,canvas.width , canvas.height);
        game.render();
        requestAnimationFrame(animate);
    }
    this.requestAnimationFrame(animate);

})