from fastapi import APIRouter, Request, Response

router = APIRouter(prefix='/api', tags=['session'])


@router.get('/session')
def session(request: Request, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'token': request.app.state.session_token}
