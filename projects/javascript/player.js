class Player {
    constructor(game) {
        this.game = game;
        this.x = 20;
        this.y = 20;
        this.width = 50;
        this.height = 50;
    }
    draw(){
        this.game.context.fillStyle = 'red';
        this.game.context.fillRect(this.x , this.y , this.width , this.height);
    }
    update(){
        window.addEventListener('keydown' , (e) => {
            switch(e.key){
                case 'ArrowUp':                   
                this.y -= 1;
                    break;
                case 'ArrowDown':
                    this.y += 1;
                    break;
                case 'ArrowLeft':                    
                    this.x -= 1;
                    break;
                case 'ArrowRight':
                    this.x += 1;
                    break;
            }
        })
    }
}
